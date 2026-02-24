import pandas as pd
import json
import os
import sys
import logging
import argparse
import hashlib
import subprocess
import time

# Disable DeepEval telemetry to prevent hangs on Windows
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "YES"
from typing import List, Dict, Any
from pathlib import Path

# Додаємо корінь проекту в path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(PROJECT_ROOT))

from src.core.llm_factory import LLMFactory, get_cost_tracker, reset_cost_tracker
from src.core.logging_config import setup_logging
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from src.models.schemas import ExtractionResult
from src.core.ontology import RelationType
from src.evaluation.metrics import calculate_safety_score, calculate_multihop_score
from src.evaluation.eval_utils import (
    compute_file_sha256,
    get_git_commit,
    canonicalize_triplets,
    compute_all_metrics,
    compute_cost_and_tokens,
    extract_taxonomy_counts,
)
from src.evaluation.eval_schema import get_baseline_csv_columns
# Import centralized prompts for optional use in experiments
# NOTE: This script uses a baseline-specific prompt, but you can use EXTRACTION_SYSTEM_PROMPT
# from src.agents.prompts for consistency with the agent pipeline
from src.agents.prompts import EXTRACTION_SYSTEM_PROMPT

logger = logging.getLogger(__name__)

# Path to new dataset 
GOLDEN_PATH = PROJECT_ROOT / "data" / "8_extraction_dataset.json"

# Utility functions now imported from eval_utils module

def load_data():
    with open(GOLDEN_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def select_cases(data: List[Dict], case_ids: List[str] | None) -> List[Dict]:
    if case_ids:
        id_set = set(case_ids)
        filtered = [c for c in data if c.get("id") in id_set]
        missing = id_set - {c.get("id") for c in filtered}
        if missing:
            raise ValueError(f"Cases not found: {missing}")
        return filtered
    return data

def evaluate_baseline(
    provider_name,
    test_cases,
    *,
    dataset_path: str,
    dataset_sha256: str,
    evaluator_name: str,
    evaluator_version: str,
    language_normalization_enabled: bool,
    temperature: float,
    seed: int,
    export_graph: bool,
    graph_results: List[Dict[str, Any]] | None,
):
    logger.info("📊 Benchmarking Baseline (Zero-Shot): %s...", provider_name)
    results = []

    try:
        llm = LLMFactory.get_llm(provider_name, temperature=temperature, seed=seed)
    except Exception as e:
        logger.warning("Skipping %s: %s", provider_name, e)
        return []

    parser = PydanticOutputParser(pydantic_object=ExtractionResult)
    
    # Use centralized extraction prompt from src/agents/prompts.py for consistency
    # across all extraction experiments (baseline and agent-based)
    allowed_relations = ", ".join([r.value for r in RelationType])
    format_instructions = parser.get_format_instructions()
    
    # Build prompt function similar to nodes.py extractor_node
    def build_extraction_prompt(input_text: str) -> str:
        return (
            f"{EXTRACTION_SYSTEM_PROMPT}\n"
            f"Use ONLY these relations: {allowed_relations}.\n"
            f"{format_instructions}\n\nText: {input_text}"
        )
    
    # Simple chain: build prompt -> LLM -> parser
    chain = (lambda x: build_extraction_prompt(x["text"])) | llm | parser

    is_groq = provider_name.startswith("groq:")

    for i, case in enumerate(test_cases):
        if is_groq and i > 0:
            logger.debug("Rate-limit pause 15s for Groq free tier")
            time.sleep(15)

        text = case["input_text"]   
        expected_triplets = case["expected_triplets"]
        
        # Reset cost tracker for this case to measure individual cost
        # Note: If we want per-case cost, we should track delta.
        # But evaluate_baseline loop is simple. Let's use delta approach similar to agent.
        
        tracker = get_cost_tracker()
        start_cost = tracker.total_cost
        start_calls = len(tracker.calls)
        
        try:
            output = chain.invoke({"text": text})
             
            predicted_dicts = []
            for f in output.facts:
                rel = f.relation.value if hasattr(f.relation, "value") else str(f.relation)
                predicted_dicts.append(
                    {
                        "source": f.source,
                        "relation": rel,
                        "target": f.target,
                        "context": getattr(f, "context", ""),
                        "quantitative_value": getattr(f, "quantitative_value", None),
                    }
                )
        except Exception as e:
            logger.warning("Error processing case %s: %s", case['id'], e)
            predicted_dicts = []

        predicted_c = canonicalize_triplets(predicted_dicts)
        expected_c = canonicalize_triplets(expected_triplets)

        # Compute all metrics using shared utility
        all_metrics = compute_all_metrics(
            predicted_c,
            expected_c,
            include_taxonomy=True,
        )
        
        strict_metrics = all_metrics["strict_metrics"]
        relaxed_metrics = all_metrics["relaxed_metrics"]
        strict_tax = all_metrics["strict_taxonomy"]
        relaxed_tax = all_metrics["relaxed_taxonomy"]


        end_cost = tracker.total_cost
        case_cost = end_cost - start_cost
        
        # Calculate tokens using shared utility
        token_stats = compute_cost_and_tokens(tracker.calls, start_calls)
        
        # Extract taxonomy counts
        strict_tax_counts = extract_taxonomy_counts(strict_tax)
        relaxed_tax_counts = extract_taxonomy_counts(relaxed_tax)

        row = {
            "provider": provider_name,
            "method": "BASELINE_ZERO_SHOT", 
            "case_id": case["id"],
            "category": case["category"],
            "input_text": text[:50] + "...",
            "expected_facts_count": len(expected_triplets),
            "predicted_facts_count": len(predicted_dicts),
            "predicted_facts_raw_count": len(predicted_dicts),
            "valid_facts": len(predicted_dicts),
            "tp_count": strict_metrics.get("tp"),
            "fp_count": strict_metrics.get("fp"),
            "fn_count": strict_metrics.get("fn"),
            "match_mode": strict_metrics.get("match_mode"),
            "graph_precision": strict_metrics["graph_precision"],
            "graph_recall": strict_metrics["graph_recall"],
            "graph_f1": strict_metrics["graph_f1"],
            "strict_graph_precision": strict_metrics["graph_precision"],
            "strict_graph_recall": strict_metrics["graph_recall"],
            "strict_graph_f1": strict_metrics["graph_f1"],
            "strict_tp_count": strict_metrics.get("tp"),
            "strict_fp_count": strict_metrics.get("fp"),
            "strict_fn_count": strict_metrics.get("fn"),
            "strict_match_mode": strict_metrics.get("match_mode"),
            "relaxed_1_1_graph_precision": relaxed_metrics["graph_precision"],
            "relaxed_1_1_graph_recall": relaxed_metrics["graph_recall"],
            "relaxed_1_1_graph_f1": relaxed_metrics["graph_f1"],
            "relaxed_1_1_tp_count": relaxed_metrics.get("tp"),
            "relaxed_1_1_fp_count": relaxed_metrics.get("fp"),
            "relaxed_1_1_fn_count": relaxed_metrics.get("fn"),
            "relaxed_1_1_match_mode": relaxed_metrics.get("match_mode"),
            "strict_entity_errors": strict_tax_counts["entity_errors"],
            "strict_relation_errors": strict_tax_counts["relation_errors"],
            "strict_numeric_errors": strict_tax_counts["numeric_errors"],
            "strict_other_errors": strict_tax_counts["other_errors"],
            "relaxed_entity_errors": relaxed_tax_counts["entity_errors"],
            "relaxed_relation_errors": relaxed_tax_counts["relation_errors"],
            "relaxed_numeric_errors": relaxed_tax_counts["numeric_errors"],
            "relaxed_other_errors": relaxed_tax_counts["other_errors"],
            "cost_usd": case_cost,
            "input_tokens": token_stats["input_tokens"],
            "output_tokens": token_stats["output_tokens"],
            "total_tokens": token_stats["total_tokens"],
            "llm_calls": token_stats["llm_calls"],
            "tracked_models": token_stats["tracked_models"],
            "dataset_path": dataset_path,
            "dataset_sha256": dataset_sha256,
            "evaluator_name": evaluator_name,
            "evaluator_version": evaluator_version,
            "language_normalization_enabled": bool(language_normalization_enabled),
            "temperature": float(temperature),
            "seed": int(seed),
        }

        results.append(row)

        if export_graph and graph_results is not None:
            graph_results.append(
                {
                    "case_id": case["id"],
                    "provider": provider_name,
                    "predicted_triplets": predicted_c,
                    "expected_triplets": expected_c,
                    "tp": strict_metrics.get("tp"),
                    "fp": strict_metrics.get("fp"),
                    "fn": strict_metrics.get("fn"),
                    "match_mode": strict_metrics.get("match_mode"),
                    "strict": {
                        "tp_triplets": strict_metrics.get("tp_triplets"),
                        "fp_triplets": strict_metrics.get("fp_triplets"),
                        "fn_triplets": strict_metrics.get("fn_triplets"),
                        "taxonomy": strict_tax.get("counts"),
                        "taxonomy_pairs": strict_tax.get("pairs"),
                    },
                    "relaxed_1_1": {
                        "tp": relaxed_metrics.get("tp"),
                        "fp": relaxed_metrics.get("fp"),
                        "fn": relaxed_metrics.get("fn"),
                        "match_mode": relaxed_metrics.get("match_mode"),
                        "tp_triplets": relaxed_metrics.get("tp_triplets"),
                        "fp_triplets": relaxed_metrics.get("fp_triplets"),
                        "fn_triplets": relaxed_metrics.get("fn_triplets"),
                        "taxonomy": relaxed_tax.get("counts"),
                        "taxonomy_pairs": relaxed_tax.get("pairs"),
                    },
                }
            )


        
        logger.info(
            "   [%s] %s -> F1: %.2f (P: %.2f R: %.2f) Cost=$%.6f", 
            provider_name,
            case['id'],
            strict_metrics['graph_f1'],
            strict_metrics['graph_precision'],
            strict_metrics['graph_recall'],
            case_cost,
        )

    return results

if __name__ == "__main__":
    setup_logging()

    parser = argparse.ArgumentParser(description="Run Direct LLM Baseline")
    parser.add_argument("--case-id", nargs="+", help="Run specific case ID(s), space-separated")
    parser.add_argument("--provider", help="Run specific provider only")
    parser.add_argument("--temperature", type=float, default=0.0, help="LLM temperature (default: 0.0)")
    parser.add_argument("--export-json", action="store_true", help="Export baseline_graph.json for audit")
    args = parser.parse_args()
    
    # LIST OF MODELS TO TEST
    if args.provider:
        models_to_test = [args.provider]
    else:
        models_to_test = ["openai:gpt-4o", "openai:gpt-4o-mini"] 
    
    test_data = load_data()
    test_data = select_cases(test_data, args.case_id)

    os.makedirs("results", exist_ok=True)
    dataset_sha256 = compute_file_sha256(GOLDEN_PATH)
    evaluator_name = "calculate_graph_metrics"
    evaluator_version = get_git_commit(PROJECT_ROOT)
    temperature = args.temperature
    seed = 42
    language_normalization_enabled = True

    graph_results: List[Dict[str, Any]] = []

    all_results = []

    for model in models_to_test:
        reset_cost_tracker()
        metrics_rows = evaluate_baseline(
            model,
            test_data,
            dataset_path=str(GOLDEN_PATH),
            dataset_sha256=dataset_sha256,
            evaluator_name=evaluator_name,
            evaluator_version=evaluator_version,
            language_normalization_enabled=language_normalization_enabled,
            temperature=temperature,
            seed=seed,
            export_graph=bool(args.export_json),
            graph_results=graph_results,
        )
        all_results.extend(metrics_rows)

    if all_results:
        df = pd.DataFrame(all_results)
        output_path = "results/baseline_results.csv"
        # Use unified CSV schema
        csv_columns = get_baseline_csv_columns()
        df.to_csv(output_path, index=False, columns=[c for c in csv_columns if c in df.columns])

        if args.export_json:
            with open("results/baseline_graph.json", "w", encoding="utf-8") as f:
                json.dump(graph_results, f, indent=2, ensure_ascii=False)

        providers_used = sorted({r.get("provider") for r in all_results if r.get("provider")})
        tracked_models_used: set[str] = set()
        match_modes_used: set[str] = set()
        for r in all_results:
            mm = r.get("match_mode")
            if mm:
                match_modes_used.add(str(mm))
            for m in (r.get("tracked_models") or "").split("|"):
                if m:
                    tracked_models_used.add(m)

        baseline_metadata = {
            "dataset_path": str(GOLDEN_PATH),
            "dataset_sha256": dataset_sha256,
            "evaluator_name": evaluator_name,
            "evaluator_version": evaluator_version,
            "match_mode": sorted(match_modes_used)[0] if len(match_modes_used) == 1 else sorted(match_modes_used),
            "relaxed_match_mode": "relaxed_1_1",
            "language_normalization_enabled": bool(language_normalization_enabled),
            "temperature": float(temperature),
            "seed": int(seed),
            "providers": providers_used,
            "tracked_models": sorted(tracked_models_used),
            "results_csv": str((PROJECT_ROOT / output_path).resolve()),
            "results_graph_json": str((PROJECT_ROOT / "results" / "baseline_graph.json").resolve()) if args.export_json else None,
        }
        with open("results/baseline_metadata.json", "w", encoding="utf-8") as f:
            json.dump(baseline_metadata, f, indent=2, ensure_ascii=False)

        print("\n" + "=" * 40)
        print("🏆 BASELINE AVERAGE SCORES")
        print("=" * 40)
        summary = df.groupby("provider")[["graph_precision", "graph_recall", "graph_f1", "cost_usd"]].mean()
        print(summary)

        print("-" * 40)
        print("AGGREGATED STATISTICS")
        for provider, group in df.groupby("provider"):
            records = group.to_dict("records")
            safety = calculate_safety_score(records)
            multihop = calculate_multihop_score(records)
            total_cost = group["cost_usd"].sum()
            print(f"[{provider}]")
            print(f"  Safety Score: {safety:.2f}")
            print(f"  Multi-hop:    {multihop:.2f}")
            print(f"  Total Cost:   ${total_cost:.6f}")

        print("=" * 40)
        logger.info("Results saved to %s", output_path)
    else:
        logger.warning("No results generated.")