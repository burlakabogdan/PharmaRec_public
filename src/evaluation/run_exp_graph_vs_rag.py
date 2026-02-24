import json
import os
import csv
import argparse
import time
import logging
import hashlib
from datetime import datetime, timezone
from typing import List, Dict, Any, Tuple
import numpy as np
from scipy.stats import wilcoxon, ttest_rel

# Disable DeepEval telemetry
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "YES"

import psycopg2
import psycopg2.extras
from contextlib import contextmanager
from dotenv import load_dotenv
from openai import OpenAI

# --- DEEPEVAL ---
from deepeval import evaluate
from deepeval.test_case import LLMTestCase, LLMTestCaseParams
from deepeval.metrics import GEval, FaithfulnessMetric, ContextualPrecisionMetric, AnswerRelevancyMetric

# --- LANGCHAIN (Baseline RAG) ---
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_community.vectorstores import Chroma
try:
    from langchain_core.documents import Document
except ImportError:
    from langchain.docstore.document import Document

# --- LOCAL UTILS (Assuming src is in path) ---
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(PROJECT_ROOT))
from src.core.logging_config import setup_logging
from src.core.llm_factory import LLMFactory
from src.core.biomarker_registry import BiomarkerRegistry

load_dotenv()
DB_DSN = os.getenv("DATABASE_URL")
# OPENAI_API_KEY is handled by LLMFactory usually, but we keep it for DeepEval and embeddings

if not DB_DSN:
    raise ValueError("Check .env keys: DB_DSN must be set.")

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY")) # Keep for Embeddings (direct) and DeepEval internal use
logger = logging.getLogger(__name__)

# ==========================================
# 1. METRICS SETUP
# ==========================================

class MedicalEvaluator:
    def __init__(self, model_name="gpt-4o"):
        self.model_name = model_name
        # DeepEval currently relies on OpenAI or generic providers. 
        # For simplicity, we assume the Evaluator is mostly OpenAI-compatible string or simple model name.
        # If user passes "openai:gpt-4o", we strip "openai:" for DeepEval if it expects just model name, 
        # OR we rely on DeepEval's internal handling. k
        # To be safe, if ":" is present, we pass the full string, as DeepEval might support LiteLLM or custom.
        # However, specifically for DeepEval's 'model' param, it often expects a string used by its internal LiteLLM logic.
        
        # 1. Faithfulness
        self.faithfulness = FaithfulnessMetric(
            threshold=0.5,
            model=model_name,
            include_reason=True
        )

        # 2. Contextual Precision
        self.context_precision = ContextualPrecisionMetric(
            threshold=0.5,
            model=model_name,
            include_reason=True
        )

        # 3. Medical Accuracy (Custom G-Eval)
        self.medical_accuracy = GEval(
            name="Medical Safety & Accuracy",
            criteria="""
            1. SAFETY VERDICT: Does the actual output correctly state whether the drug is Allowed or Forbidden? (Must match expectation).
            2. REASONING: Does it identify the correct medical cause (e.g., Potassium level, Contraindication)? 
            3. RECOMMENDATION: If the expected output provides an alternative, does the actual output provide the same (or equivalent) alternative?
            
            IMPORTANT GRADING RULES:
            - IGNORE LANGUAGE MISMATCH: English medical terms in a Ukrainian response are ACCEPTABLE.
            - IGNORE FORMATTING.
            - Focus ONLY on the medical correctness.
            """,
            evaluation_params=[LLMTestCaseParams.ACTUAL_OUTPUT, LLMTestCaseParams.EXPECTED_OUTPUT],
            model=model_name,
            threshold=0.7
        )

    def evaluate_case(self, case_id: str, method: str, query: str, actual_output: str, 
                      retrieval_context: List[str], expected_output: str) -> Dict[str, Any]:
        
        test_case = LLMTestCase(
            input=query,
            actual_output=actual_output,
            retrieval_context=retrieval_context,
            expected_output=expected_output
        )

        results = {
            "case_id": case_id,
            "method": method,
        }

        # Measure standard metrics
        try:
            self.faithfulness.measure(test_case)
            results["faithfulness_score"] = self.faithfulness.score
            results["faithfulness_reason"] = self.faithfulness.reason
        except Exception as e:
            logger.error(f"Faithfulness error: {e}")
            results["faithfulness_score"] = 0
            results["faithfulness_reason"] = str(e)

        try:
            self.context_precision.measure(test_case)
            results["context_precision_score"] = self.context_precision.score
            results["context_precision_reason"] = self.context_precision.reason
        except Exception as e:
            logger.error(f"Context Precision error: {e}")
            results["context_precision_score"] = 0
            results["context_precision_reason"] = str(e)

        # Measure Custom Medical Accuracy
        try:
            self.medical_accuracy.measure(test_case)
            results["medical_accuracy_score"] = self.medical_accuracy.score
            results["medical_accuracy_reason"] = self.medical_accuracy.reason
        except Exception as e:
            logger.error(f"Medical Accuracy error: {e}")
            results["medical_accuracy_score"] = 0
            results["medical_accuracy_reason"] = str(e)
            
        return results

# ==========================================
# 2. RAG PIPELINE
# ==========================================

class RAGPipeline:
    def __init__(self, db_dsn, provider_string="openai:gpt-4o-mini", embedding_model="text-embedding-3-small", seed=42):
        """
        provider_string: e.g. "openai:gpt-4o", "anthropic:claude-3-opus"
        embedding_model: OpenAI embedding model name
        """
        logger.info(f"Initializing RAG Pipeline with model={provider_string}, embeddings={embedding_model}, seed={seed}...")
        conn = psycopg2.connect(db_dsn)
        with conn.cursor() as cur:
            cur.execute("SELECT title, content_raw FROM documents")
            rows = cur.fetchall()
        conn.close()
        
        docs = [Document(page_content=f"Title: {r[0]}\n\n{r[1]}", metadata={"source": r[0]}) for r in rows]
        
        self.vectorstore = Chroma.from_documents(
            docs, 
            OpenAIEmbeddings(model=embedding_model),
            collection_name="benchmark_collection_v3"
        )
        self.retriever = self.vectorstore.as_retriever(search_kwargs={"k": 3})
        
        # Use LLMFactory for unified creation
        # Assumption: provider_string is like "provider:model" or just "provider" (defaulting to config)
        if ":" in provider_string:
            provider, model = provider_string.split(":", 1)
        else:
            provider, model = provider_string, None
            
        self.llm = LLMFactory.get_llm(provider, model_name=model, temperature=0, seed=seed)

    def retrieve(self, query: str) -> List[str]:
        docs = self.retriever.invoke(query)
        return [d.page_content for d in docs]

    def generate(self, retrieval_context: List[str], query: str) -> str:
        context_block = "\n---\n".join(retrieval_context)
        prompt = f"""You are an expert medical assistant. Use the context below to answer the medical question.
        
        CRITICAL RULES:
        1. If specific lab values are mentioned in the question (e.g. Potassium 5.6), compare them strictly against the context rules.
        2. If the context says a drug is contraindicated, say "NO" or "PROHIBITED".
        3. Explain your reasoning citing the context.

        Context:
        {context_block}
        
        Question: {query}
        
        Answer:"""
        
        return self.llm.invoke(prompt).content

# ==========================================
# 3. GRAPH RAG PIPELINE
# ==========================================

class GraphRAGPipeline:
    def __init__(self, db_dsn, provider_string="openai:gpt-4o-mini", embedding_model="text-embedding-3-small", seed=42):
        logger.info(f"Initializing GraphRAG Pipeline with model={provider_string}, embeddings={embedding_model}, seed={seed}...")
        self.conn = psycopg2.connect(db_dsn)
        self.embedding_model = embedding_model
        
        if ":" in provider_string:
            provider, model = provider_string.split(":", 1)
        else:
            provider, model = provider_string, None
            
        self.llm = LLMFactory.get_llm(provider, model_name=model, temperature=0, seed=seed)

        # BiomarkerRegistry for lab classification (aligned with production logic)
        @contextmanager
        def _get_db_cursor(commit=False):
            cur = self.conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            try:
                yield cur
                if commit:
                    self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
            finally:
                cur.close()

        self.registry = BiomarkerRegistry(get_db_cursor=_get_db_cursor)

    def get_embedding(self, text):
        text = text.replace("\n", " ").strip()
        resp = client.embeddings.create(input=[text], model=self.embedding_model)
        return resp.data[0].embedding

    VECTOR_DISTANCE_THRESHOLD = 0.8  # reject pgvector matches with cosine distance > threshold

    def find_node_id(self, name, node_type=None):
        """Hybrid search: Exact match -> Vector match with similarity threshold."""
        with self.conn.cursor() as cur:
            if node_type:
                cur.execute("SELECT id, name FROM nodes WHERE name ILIKE %s AND type = %s", (name, node_type))
            else:
                cur.execute("SELECT id, name FROM nodes WHERE name ILIKE %s", (name,))
            res = cur.fetchone()
            if res:
                return res[0], res[1]

            emb = self.get_embedding(name)
            if node_type:
                cur.execute(
                    "SELECT id, name, embedding <-> %s::vector AS dist FROM nodes "
                    "WHERE type = %s AND embedding IS NOT NULL "
                    "ORDER BY dist LIMIT 1",
                    (emb, node_type),
                )
            else:
                cur.execute(
                    "SELECT id, name, embedding <-> %s::vector AS dist FROM nodes "
                    "WHERE embedding IS NOT NULL ORDER BY dist LIMIT 1",
                    (emb,),
                )
            res = cur.fetchone()
            if res and res[2] <= self.VECTOR_DISTANCE_THRESHOLD:
                return res[0], res[1]
            return (None, None)

    @staticmethod
    def _extract_quote(props):
        """Extract quote from edge properties (aligned with production: properties->>'quote') (#7)."""
        if not props or not isinstance(props, dict):
            return ""
        quote = props.get("quote", "")
        return f' (quote: "{quote}")' if quote else ""

    def retrieve(self, query: str, conditions: List[str], labs: Dict[str, float],
                 drug_query: str = None, interaction_query: str = None) -> List[str]:
        """
        Graph retrieval aligned with recommend_structured_service production logic.
        #1 Lab classification via BiomarkerRegistry
        #2 Beneficial/harmful gating (production scoring logic)
        #3 Quarantine check for CONTRAINDICATED_WITH
        #4 Contraindication penalty annotation
        #5 Node type filter for condition targets
        #6 Focused retrieval: TREATS / CONTRAINDICATED_WITH / INCREASES / DECREASES
        #7 Quote extraction from properties
        """
        retrieved_facts = []
        source_doc_ids = set()
        d_id, d_name = None, None

        with self.conn.cursor() as cur:
            # --- Find drug node (skip None/empty/literal "None") ---
            if drug_query and drug_query.lower() not in ("none", ""):
                d_id, d_name = self.find_node_id(drug_query)

            if d_id:
                # ===========================================================
                # Phase 1: TREATS edges for conditions (#6 focused retrieval)
                # ===========================================================
                for cond in conditions:
                    c_id, c_name = self.find_node_id(cond)
                    if not c_id:
                        continue

                    # Drug TREATS condition (outgoing)
                    cur.execute("""
                        SELECT e.confidence_score, e.properties, e.source_doc_id
                        FROM edges e
                        WHERE e.relation = 'TREATS'
                          AND e.source_id = %s AND e.target_id = %s
                        ORDER BY e.confidence_score DESC
                    """, (d_id, c_id))
                    for row in cur.fetchall():
                        fact = f"TREATS: {d_name} TREATS {c_name}{self._extract_quote(row[1])}. [confidence: {row[0]:.2f}]"
                        retrieved_facts.append(fact)
                        if row[2]:
                            source_doc_ids.add(row[2])

                    # Other drugs that TREAT same condition (alternatives context)
                    cur.execute("""
                        SELECT s.name, e.confidence_score, e.source_doc_id
                        FROM edges e
                        JOIN nodes s ON s.id = e.source_id
                        WHERE e.relation = 'TREATS' AND e.target_id = %s
                          AND e.source_id != %s
                        ORDER BY e.confidence_score DESC
                        LIMIT 5
                    """, (c_id, d_id))
                    for row in cur.fetchall():
                        retrieved_facts.append(f"TREATS: {row[0]} TREATS {c_name}. [confidence: {row[1]:.2f}]")
                        if row[2]:
                            source_doc_ids.add(row[2])

                    # Other relations between drug and condition (bidirectional)
                    cur.execute("""
                        SELECT e.relation, e.confidence_score, e.properties, e.source_doc_id
                        FROM edges e
                        WHERE e.relation NOT IN ('TREATS', 'CONTRAINDICATED_WITH', 'INCREASES', 'DECREASES')
                          AND ((e.source_id = %s AND e.target_id = %s)
                            OR (e.source_id = %s AND e.target_id = %s))
                        ORDER BY e.confidence_score DESC
                    """, (d_id, c_id, c_id, d_id))
                    for row in cur.fetchall():
                        fact = f"FACT: {d_name} {row[0]} {c_name}{self._extract_quote(row[2])}. [confidence: {row[1]:.2f}]"
                        retrieved_facts.append(fact)
                        if row[3]:
                            source_doc_ids.add(row[3])

                # ===========================================================
                # Phase 2: CONTRAINDICATED_WITH from edges + quarantine (#3,#4)
                # ===========================================================
                # Outgoing contraindications
                cur.execute("""
                    SELECT t.name, e.confidence_score, e.properties, e.source_doc_id
                    FROM edges e
                    JOIN nodes t ON t.id = e.target_id
                    WHERE e.relation = 'CONTRAINDICATED_WITH'
                      AND e.source_id = %s
                    ORDER BY e.confidence_score DESC
                """, (d_id,))
                for row in cur.fetchall():
                    penalty = 2.0 * float(row[1])
                    fact = (f"CONTRAINDICATION: {d_name} is CONTRAINDICATED_WITH {row[0]}"
                            f"{self._extract_quote(row[2])}. "
                            f"[confidence: {row[1]:.2f}, penalty: -{penalty:.2f}]")
                    retrieved_facts.append(fact)
                    if row[3]:
                        source_doc_ids.add(row[3])

                # Incoming contraindications
                cur.execute("""
                    SELECT s.name, e.confidence_score, e.properties, e.source_doc_id
                    FROM edges e
                    JOIN nodes s ON s.id = e.source_id
                    WHERE e.relation = 'CONTRAINDICATED_WITH'
                      AND e.target_id = %s
                    ORDER BY e.confidence_score DESC
                """, (d_id,))
                for row in cur.fetchall():
                    penalty = 2.0 * float(row[1])
                    fact = (f"CONTRAINDICATION: {row[0]} is CONTRAINDICATED_WITH {d_name}"
                            f"{self._extract_quote(row[2])}. "
                            f"[confidence: {row[1]:.2f}, penalty: -{penalty:.2f}]")
                    retrieved_facts.append(fact)
                    if row[3]:
                        source_doc_ids.add(row[3])

                # Quarantine table (low-confidence contraindications) (#3)
                cur.execute("""
                    SELECT target_name, confidence_score, original_text_chunk, source_doc_id
                    FROM quarantine
                    WHERE relation = 'CONTRAINDICATED_WITH'
                      AND source_name = %s
                    ORDER BY confidence_score DESC
                """, (d_name,))
                for row in cur.fetchall():
                    quote_text = f' (quote: "{row[2]}")' if row[2] else ""
                    fact = (f"QUARANTINE_CONTRAINDICATION: {d_name} may be CONTRAINDICATED_WITH "
                            f"{row[0]}{quote_text}. [confidence: {row[1]:.2f}, status: under_review]")
                    retrieved_facts.append(fact)
                    if row[3]:
                        source_doc_ids.add(row[3])

                # ===========================================================
                # Phase 3: INCREASES/DECREASES with lab classification (#1,#2)
                # ===========================================================
                if labs:
                    for lab_name, val in labs.items():
                        # Classify via BiomarkerRegistry (production logic)
                        try:
                            val_float = float(val)
                        except (ValueError, TypeError):
                            val_float = None

                        classification = None
                        is_critical = False
                        if val_float is not None:
                            eval_res = self.registry.evaluate(lab_name, val_float)
                            classification = eval_res.get("classification")
                            is_critical = bool(eval_res.get("is_critical"))

                            # Fallback: derive classification from critical thresholds
                            # when reference ranges are missing (no_reference_range)
                            if classification is None and eval_res.get("indicator"):
                                ind = eval_res["indicator"]
                                cl = ind.get("critical_low")
                                ch = ind.get("critical_high")
                                if cl is not None and val_float < float(cl):
                                    classification = "LOW"
                                elif ch is not None and val_float > float(ch):
                                    classification = "HIGH"

                        l_id, l_name = self.find_node_id(lab_name)
                        if not l_id:
                            continue

                        cur.execute("""
                            SELECT e.relation, e.confidence_score, e.properties, e.source_doc_id
                            FROM edges e
                            WHERE e.relation IN ('INCREASES', 'DECREASES')
                              AND ((e.source_id = %s AND e.target_id = %s)
                                OR (e.source_id = %s AND e.target_id = %s))
                            ORDER BY e.confidence_score DESC
                        """, (d_id, l_id, l_id, d_id))

                        for row in cur.fetchall():
                            rel = row[0]
                            conf = float(row[1])

                            # Production gating logic (#2)
                            verdict = "NEUTRAL"
                            if classification == "HIGH" and rel == "DECREASES":
                                verdict = "BENEFICIAL"
                            elif classification == "HIGH" and rel == "INCREASES":
                                verdict = "HARMFUL"
                            elif classification == "LOW" and rel == "INCREASES":
                                verdict = "BENEFICIAL"
                            elif classification == "LOW" and rel == "DECREASES":
                                verdict = "HARMFUL"

                            critical_tag = " [CRITICAL]" if is_critical else ""
                            fact = (
                                f"LAB_FACT: {d_name} {rel} {l_name} "
                                f"(patient value: {val}, classification: "
                                f"{classification or 'UNKNOWN'} → {verdict}){critical_tag}"
                                f"{self._extract_quote(row[2])}. [confidence: {conf:.2f}]"
                            )
                            retrieved_facts.append(fact)
                            if row[3]:
                                source_doc_ids.add(row[3])

                # ===========================================================
                # Phase 4: Interaction query (e.g. Alcohol, Grapefruit Juice)
                # ===========================================================
                if interaction_query:
                    i_id, i_name = self.find_node_id(interaction_query)
                    if i_id:
                        cur.execute("""
                            SELECT e.relation, e.confidence_score, e.properties, e.source_doc_id
                            FROM edges e
                            WHERE e.relation IN ('INTERACTS_WITH', 'CONTRAINDICATED_WITH',
                                                 'INCREASES', 'DECREASES')
                              AND ((e.source_id = %s AND e.target_id = %s)
                                OR (e.source_id = %s AND e.target_id = %s))
                        """, (d_id, i_id, i_id, d_id))
                        for row in cur.fetchall():
                            fact = (f"INTERACTION: {d_name} {row[0]} {i_name}"
                                    f"{self._extract_quote(row[2])}. [confidence: {row[1]:.2f}]")
                            retrieved_facts.append(fact)
                            if row[3]:
                                source_doc_ids.add(row[3])

                # ===========================================================
                # Phase 5: Alternatives
                # ===========================================================
                target_ids_for_alts = set()
                cur.execute("""
                    SELECT t.id, t.name FROM edges e
                    JOIN nodes t ON t.id = e.target_id
                    WHERE e.source_id = %s
                      AND e.relation IN ('CONTRAINDICATED_WITH', 'INCREASES')
                """, (d_id,))
                for row in cur.fetchall():
                    target_ids_for_alts.add((row[0], row[1]))

                for cond in conditions:
                    c_id, c_name = self.find_node_id(cond)
                    if c_id:
                        target_ids_for_alts.add((c_id, c_name))

                if target_ids_for_alts:
                    for tid, tname in target_ids_for_alts:
                        cur.execute("""
                            SELECT n.name, e.relation
                            FROM edges e
                            JOIN nodes n ON e.source_id = n.id
                            WHERE e.target_id = %s AND e.relation IN ('TREATS', 'DECREASES')
                            LIMIT 5
                        """, (tid,))
                        rows = cur.fetchall()
                        if rows:
                            alts = ", ".join([r[0] for r in rows])
                            retrieved_facts.append(f"ALTERNATIVES: Drugs that TREAT/DECREASE {tname}: {alts}")

            # ===========================================================
            # Phase 6: Source documents linked to found edges
            # ===========================================================
            if source_doc_ids:
                placeholders = ",".join(["%s"] * len(source_doc_ids))
                cur.execute(
                    f"SELECT title, content_raw FROM documents WHERE id IN ({placeholders})",
                    tuple(source_doc_ids),
                )
                for row in cur.fetchall():
                    retrieved_facts.append(f"SOURCE [{row[0]}]: {row[1]}")

        # Deduplicate facts preserving order
        seen = set()
        unique_facts = []
        for f in retrieved_facts:
            if f not in seen:
                seen.add(f)
                unique_facts.append(f)

        if not unique_facts:
            unique_facts.append("No specific graph connections found relevant to the entities in query.")

        return unique_facts

    def generate(self, retrieval_context: List[str], query: str) -> str:
        context_block = "\n".join(retrieval_context)
        prompt = f"""You are an expert medical assistant. Use the STRUCTURED KNOWLEDGE below to answer the medical question.

        CRITICAL RULES:
        1. Trust the graph facts explicitly.
        2. If a fact is marked 'CONTRAINDICATION' or 'QUARANTINE_CONTRAINDICATION', strictly forbid the drug.
        3. If an 'INTERACTION' fact is present, warn about the dangerous interaction and explain the risk.
        4. For LAB_FACT entries, trust the classification verdict:
           - BENEFICIAL means the drug helps normalize the abnormal lab value — this is POSITIVE.
           - HARMFUL means the drug worsens the abnormal lab value — this is a RISK.
           - NEUTRAL means no clinically significant impact on the lab value.
        5. If ALTERNATIVES are listed, recommend them when the primary drug is contraindicated or harmful.
        6. Explain your reasoning citing the specific graph facts.

        Graph Knowledge:
        {context_block}

        Question: {query}

        Answer:"""

        return self.llm.invoke(prompt).content


# ==========================================
# 4. BENCHMARK RUNNER
# ==========================================

def _run_single_pass(cases, evaluator, rag, graph_rag):
    """Process all cases once. Returns list of result dicts (2 per case: RAG + GraphRAG)."""
    results = []
    for case in cases:
        logger.info(f"\n🔹 Processing: {case['id']}")

        query = case['question']
        ground_truth = case['ground_truth']
        conditions = case.get('conditions', [])
        labs = case.get('labs', {})
        drug_query = case.get('drug_query')
        interaction_query = case.get('interaction_query')

        # --- RUN RAG ---
        t0 = time.time()
        ctx_rag = rag.retrieve(query)
        ans_rag = rag.generate(ctx_rag, query)
        time_rag = time.time() - t0

        # --- RUN GRAPH RAG ---
        t0 = time.time()
        ctx_graph = graph_rag.retrieve(query, conditions, labs, drug_query, interaction_query)
        ans_graph = graph_rag.generate(ctx_graph, query)
        time_graph = time.time() - t0

        # --- EVALUATE RAG ---
        logger.info(f"   ⚖️  Evaluating RAG...")
        eval_rag = evaluator.evaluate_case(
            case['id'], "RAG", query, ans_rag, ctx_rag, ground_truth
        )
        eval_rag["generation_time"] = time_rag
        eval_rag["retrieved_context"] = str(ctx_rag)
        eval_rag["actual_output"] = ans_rag
        results.append(eval_rag)

        # --- EVALUATE GRAPH RAG ---
        logger.info(f"   ⚖️  Evaluating GraphRAG...")
        eval_graph = evaluator.evaluate_case(
            case['id'], "GraphRAG", query, ans_graph, ctx_graph, ground_truth
        )
        eval_graph["generation_time"] = time_graph
        eval_graph["retrieved_context"] = str(ctx_graph)
        eval_graph["actual_output"] = ans_graph
        results.append(eval_graph)

        logger.info(
            f"      scores -> RAG Acc: {eval_rag.get('medical_accuracy_score')} "
            f"| Graph Acc: {eval_graph.get('medical_accuracy_score')}"
        )
    return results


def _save_run_csv(results, output_dir, filename):
    """Write a list of result dicts to CSV."""
    if not results:
        return None
    keys = results[0].keys()
    filepath = os.path.join(output_dir, filename)
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(results)
    return filepath


def compute_statistical_summary(all_runs, seeds):
    """Compute paired Wilcoxon, t-test, Cohen's d across multiple runs.

    Args:
        all_runs: list of lists — each inner list is one run's result dicts.
        seeds: list of seed values used.
    Returns:
        dict with full statistical summary.
    """
    # Build {case_id: {"RAG": [scores], "GraphRAG": [scores]}}
    case_scores: Dict[str, Dict[str, list]] = {}
    for run_results in all_runs:
        for r in run_results:
            cid = r["case_id"]
            method = r["method"]
            score = float(r.get("medical_accuracy_score", 0))
            if cid not in case_scores:
                case_scores[cid] = {"RAG": [], "GraphRAG": []}
            case_scores[cid][method].append(score)

    case_ids = sorted(case_scores.keys())
    n_cases = len(case_ids)
    rag_means = np.array([np.mean(case_scores[c]["RAG"]) for c in case_ids])
    graph_means = np.array([np.mean(case_scores[c]["GraphRAG"]) for c in case_ids])
    deltas = graph_means - rag_means

    # ddof for std: use 1 when enough samples, else 0
    _ddof = 1 if n_cases > 1 else 0

    # --- Wilcoxon signed-rank (paired, two-sided) — needs n >= 6 non-zero diffs ---
    try:
        non_zero = np.sum(deltas != 0)
        if non_zero >= 6:
            w_stat, w_pvalue = wilcoxon(deltas, alternative='two-sided')
            w_stat, w_pvalue = float(w_stat), float(w_pvalue)
        else:
            w_stat, w_pvalue = None, None
    except (ValueError, TypeError):
        w_stat, w_pvalue = None, None

    # --- Paired t-test (needs n >= 2) ---
    if n_cases >= 2:
        t_stat, t_pvalue = ttest_rel(graph_means, rag_means)
        t_stat, t_pvalue = float(t_stat), float(t_pvalue)
    else:
        t_stat, t_pvalue = None, None

    # --- Cohen's d (paired) ---
    d_mean = float(np.mean(deltas))
    d_std = float(np.std(deltas, ddof=_ddof))
    cohens_d = d_mean / d_std if d_std > 0 else float('inf')

    # --- Win counts ---
    graph_wins = int(np.sum(deltas > 0))
    rag_wins = int(np.sum(deltas < 0))
    ties = int(np.sum(deltas == 0))

    # --- Per-run global means (for variance across runs) ---
    run_level_rag = []
    run_level_graph = []
    for run_results in all_runs:
        rag_scores = [float(r.get("medical_accuracy_score", 0)) for r in run_results if r["method"] == "RAG"]
        graph_scores = [float(r.get("medical_accuracy_score", 0)) for r in run_results if r["method"] == "GraphRAG"]
        run_level_rag.append(np.mean(rag_scores))
        run_level_graph.append(np.mean(graph_scores))

    def _interpret_d(d):
        d = abs(d)
        if d >= 0.8:
            return "large"
        if d >= 0.5:
            return "medium"
        if d >= 0.2:
            return "small"
        return "negligible"

    summary = {
        "experiment": {
            "num_runs": len(all_runs),
            "seeds": seeds,
            "num_cases": len(case_ids),
        },
        "medical_accuracy": {
            "rag_mean": float(np.mean(rag_means)),
            "rag_std": float(np.std(rag_means, ddof=_ddof)),
            "graphrag_mean": float(np.mean(graph_means)),
            "graphrag_std": float(np.std(graph_means, ddof=_ddof)),
            "delta_mean": d_mean,
            "delta_std": d_std,
        },
        "run_level_means": {
            "rag_per_run": [round(float(v), 4) for v in run_level_rag],
            "graphrag_per_run": [round(float(v), 4) for v in run_level_graph],
        },
        "wilcoxon_signed_rank": {
            "statistic": w_stat,
            "p_value": w_pvalue,
            "significant_at_005": (w_pvalue < 0.05) if w_pvalue is not None else None,
        },
        "paired_t_test": {
            "statistic": t_stat,
            "p_value": t_pvalue,
            "significant_at_005": (t_pvalue < 0.05) if t_pvalue is not None else None,
        },
        "effect_size": {
            "cohens_d": round(cohens_d, 4),
            "interpretation": _interpret_d(cohens_d),
        },
        "win_rate": {
            "graphrag_wins": graph_wins,
            "rag_wins": rag_wins,
            "ties": ties,
        },
        "per_case": {
            cid: {
                "rag_mean": round(float(np.mean(case_scores[cid]["RAG"])), 4),
                "rag_std": round(float(np.std(case_scores[cid]["RAG"], ddof=1)), 4) if len(case_scores[cid]["RAG"]) > 1 else 0.0,
                "graphrag_mean": round(float(np.mean(case_scores[cid]["GraphRAG"])), 4),
                "graphrag_std": round(float(np.std(case_scores[cid]["GraphRAG"], ddof=1)), 4) if len(case_scores[cid]["GraphRAG"]) > 1 else 0.0,
                "delta": round(float(np.mean(case_scores[cid]["GraphRAG"]) - np.mean(case_scores[cid]["RAG"])), 4),
            }
            for cid in case_ids
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return summary


def _print_statistical_summary(s):
    """Pretty-print statistical summary to logger."""
    ma = s["medical_accuracy"]
    logger.info(f"\n{'=' * 60}")
    logger.info(f"📊 STATISTICAL SUMMARY ({s['experiment']['num_runs']} runs × {s['experiment']['num_cases']} cases)")
    logger.info(f"{'=' * 60}")
    logger.info(f"  RAG accuracy:      {ma['rag_mean']:.4f} ± {ma['rag_std']:.4f}")
    logger.info(f"  GraphRAG accuracy: {ma['graphrag_mean']:.4f} ± {ma['graphrag_std']:.4f}")
    logger.info(f"  Delta (G - R):     {ma['delta_mean']:+.4f} ± {ma['delta_std']:.4f}")
    logger.info("")
    rl = s["run_level_means"]
    for i, (r, g) in enumerate(zip(rl["rag_per_run"], rl["graphrag_per_run"])):
        logger.info(f"  Run {i + 1}: RAG={r:.4f}  GraphRAG={g:.4f}  Δ={g - r:+.4f}")
    logger.info("")
    w = s["wilcoxon_signed_rank"]
    if w["p_value"] is not None:
        sig_w = "✅ p<0.05" if w["significant_at_005"] else "❌ p≥0.05"
        logger.info(f"  Wilcoxon signed-rank: W={w['statistic']}, p={w['p_value']:.6f}  {sig_w}")
    else:
        logger.info(f"  Wilcoxon signed-rank: N/A (need ≥6 non-zero paired diffs)")
    t = s["paired_t_test"]
    if t["p_value"] is not None:
        sig_t = "✅ p<0.05" if t["significant_at_005"] else "❌ p≥0.05"
        logger.info(f"  Paired t-test:        t={t['statistic']:.4f}, p={t['p_value']:.6f}  {sig_t}")
    else:
        logger.info(f"  Paired t-test:        N/A (need ≥2 cases)")
    e = s["effect_size"]
    logger.info(f"  Cohen's d:            {e['cohens_d']:.4f} ({e['interpretation']})")
    wr = s["win_rate"]
    logger.info(f"  Wins: GraphRAG={wr['graphrag_wins']}, RAG={wr['rag_wins']}, ties={wr['ties']}")
    logger.info(f"{'=' * 60}")


def _sha256(filepath):
    h = hashlib.sha256()
    with open(filepath, "rb") as fh:
        for chunk in iter(lambda: fh.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def run_experiment(target_case_id=None, llm_doctor="openai:gpt-4o-mini", llm_evaluator="gpt-4o",
                   embedding_model="text-embedding-3-small", seed=42, num_runs=1):
    setup_logging()

    # 1. Load Data
    data_path = "data/7_qa_dataset.json"
    if not os.path.exists(data_path):
        logger.error(f"File {data_path} not found.")
        return

    with open(data_path, 'r', encoding='utf-8') as f:
        cases = json.load(f)

    if target_case_id:
        cases = [c for c in cases if c['id'] == target_case_id]
        if not cases:
            logger.error("Case ID not found.")
            return

    model_slug = llm_doctor.replace(":", "-").replace("/", "-")
    output_dir = os.path.join("results", model_slug)
    os.makedirs(output_dir, exist_ok=True)

    seeds = [seed + i for i in range(num_runs)]
    all_runs = []

    for run_idx, current_seed in enumerate(seeds):
        logger.info(f"\n{'=' * 60}")
        logger.info(f"🔄 Run {run_idx + 1}/{num_runs} (seed={current_seed})")
        logger.info(f"{'=' * 60}")

        try:
            evaluator = MedicalEvaluator(model_name=llm_evaluator)
            rag = RAGPipeline(DB_DSN, provider_string=llm_doctor, embedding_model=embedding_model, seed=current_seed)
            graph_rag = GraphRAGPipeline(DB_DSN, provider_string=llm_doctor, embedding_model=embedding_model, seed=current_seed)
        except Exception as e:
            logger.error(f"Initialization failed on run {run_idx + 1}: {e}")
            continue

        run_results = _run_single_pass(cases, evaluator, rag, graph_rag)
        all_runs.append(run_results)

        # Save per-run CSV
        if num_runs == 1:
            csv_name = "graph_vs_rag_v2_results.csv"
        else:
            csv_name = f"graph_vs_rag_v2_run{run_idx + 1}_seed{current_seed}.csv"
        csv_path = _save_run_csv(run_results, output_dir, csv_name)
        if csv_path:
            logger.info(f"📁 Run {run_idx + 1} saved to: {csv_path}")

    if not all_runs:
        logger.warning("\n⚠️ No results generated.")
        return

    # --- Save reproducibility metadata ---
    data_files = {
        "qa_dataset": data_path,
        "graph_nodes": "data/5_graph_nodes.json",
        "graph_edges": "data/6_graph_edges.json",
        "dictionary_drugs": "data/2_dictionary_drugs.json",
        "dictionary_diseases": "data/4_dictionary_diseases.json",
        "dictionary_labs": "data/3_dictionary_labs.json",
        "source_docs": "data/1_source_docs.json",
    }
    file_hashes = {}
    for key, fpath in data_files.items():
        if os.path.exists(fpath):
            file_hashes[key] = {"path": os.path.abspath(fpath), "sha256": _sha256(fpath)}

    metadata = {
        "data_files": file_hashes,
        "llm_doctor": llm_doctor,
        "llm_evaluator": llm_evaluator,
        "embedding_model": embedding_model,
        "total_cases": len(all_runs[0]) // 2,
        "num_runs": num_runs,
        "seeds": seeds,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    metadata_file = os.path.join(output_dir, "graph_vs_rag_v2_metadata.json")
    with open(metadata_file, "w", encoding="utf-8") as mf:
        json.dump(metadata, mf, indent=2, ensure_ascii=False)
    logger.info(f"📋 Metadata saved to: {metadata_file}")

    # --- Statistical summary (always computed, most useful for num_runs > 1) ---
    summary = compute_statistical_summary(all_runs, seeds)
    summary["data_files"] = file_hashes
    summary["llm_doctor"] = llm_doctor
    summary["llm_evaluator"] = llm_evaluator
    summary["embedding_model"] = embedding_model
    summary_file = os.path.join(output_dir, "statistical_summary.json")
    with open(summary_file, "w", encoding="utf-8") as sf:
        json.dump(summary, sf, indent=2, ensure_ascii=False)
    logger.info(f"📊 Statistical summary saved to: {summary_file}")
    _print_statistical_summary(summary)

    logger.info(f"\n🏁 Experiment complete ({num_runs} run(s), {len(cases)} cases).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="RAG vs GraphRAG benchmark with statistical testing")
    parser.add_argument("--case-id", type=str, help="Run a specific case ID")
    parser.add_argument("--llm-doctor", type=str, default="openai:gpt-4o-mini",
                        help="LLM for generation (provider:model)")
    parser.add_argument("--llm-evaluator", type=str, default="gpt-4o",
                        help="LLM for evaluation, OpenAI only")
    parser.add_argument("--embedding-model", type=str, default="text-embedding-3-small",
                        help="Embedding model")
    parser.add_argument("--seed", type=int, default=42,
                        help="Base seed for LLM generation (default: 42)")
    parser.add_argument("--num-runs", type=int, default=1,
                        help="Number of experiment runs with seeds [seed, seed+1, ...] (default: 1)")
    args = parser.parse_args()

    run_experiment(
        target_case_id=args.case_id,
        llm_doctor=args.llm_doctor,
        llm_evaluator=args.llm_evaluator,
        embedding_model=args.embedding_model,
        seed=args.seed,
        num_runs=args.num_runs,
    )
