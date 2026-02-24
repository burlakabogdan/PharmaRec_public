import argparse
import csv
import json
import os
import sys
import logging
import hashlib
import subprocess
import time
from pathlib import Path
from typing import List, Dict, Any

# Disable DeepEval telemetry to prevent hangs on Windows
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "YES"

# Setup Path to include project root BEFORE importing src modules
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.append(str(PROJECT_ROOT))

from src.agents.workflow import create_graph
from src.core.config import get_settings
from src.core.logging_config import setup_logging
from src.core.llm_factory import get_cost_tracker, reset_cost_tracker
from src.evaluation.metrics import calculate_safety_score, calculate_multihop_score
from src.evaluation.eval_utils import (
    compute_file_sha256,
    get_git_commit,
    canonicalize_triplets,
    compute_all_metrics,
    compute_cost_and_tokens,
    extract_taxonomy_counts,
)
from src.evaluation.eval_schema import get_agentic_csv_columns


logger = logging.getLogger(__name__)


logger = logging.getLogger(__name__)


GOLDEN_PATH = PROJECT_ROOT / "data" / "8_extraction_dataset.json"
RESULTS_PATH = PROJECT_ROOT / "results" / "agentic_results.csv"
GRAPH_PATH = PROJECT_ROOT / "results" / "agentic_graph.json"
METADATA_PATH = PROJECT_ROOT / "results" / "agentic_metadata.json"


# Utility functions now imported from eval_utils module


def _get_result_paths(case_ids: List[str] | None, provider: str | None):
    """
    Generate result file paths based on case_ids and provider.
    
    If both case_ids and provider are specified, creates unique filenames:
    - agentic_graph_CASE_A_001_EN_openai_gpt-4o-mini.json
    - agentic_metadata_CASE_A_001_EN_openai_gpt-4o-mini.json
    - agentic_results_CASE_A_001_EN_openai_gpt-4o-mini.csv
    
    For multiple case_ids the IDs are joined with '+':
    - agentic_results_CASE_A_001_EN+CASE_B_002_EN_openai_gpt-4o-mini.csv
    
    If the combined suffix is too long (>120 chars), a short hash is used instead.
    
    Otherwise, uses default filenames.
    
    Args:
        case_ids: List of case IDs (e.g., ['CASE_A_001_EN', 'CASE_B_002_EN'])
        provider: Provider string (e.g., 'openai:gpt-4o-mini-2024-07-18')
    
    Returns:
        Tuple of (results_path, graph_path, metadata_path)
    """
    results_dir = PROJECT_ROOT / "results"
    
    # If both case_ids and provider specified, create unique names
    if case_ids and provider:
        # Sanitize provider name for filename (remove special chars)
        provider_clean = provider.replace(":", "_").replace("/", "_")
        
        # Join case IDs; use hash if too long for a filename
        cases_part = "+".join(case_ids)
        suffix = f"{cases_part}_{provider_clean}"
        if len(suffix) > 120:
            short_hash = hashlib.md5(cases_part.encode()).hexdigest()[:8]
            suffix = f"{len(case_ids)}cases_{short_hash}_{provider_clean}"
        
        results_path = results_dir / f"agentic_results_{suffix}.csv"
        graph_path = results_dir / f"agentic_graph_{suffix}.json"
        metadata_path = results_dir / f"agentic_metadata_{suffix}.json"
    else:
        # Use default filenames
        results_path = results_dir / "agentic_results.csv"
        graph_path = results_dir / "agentic_graph.json"
        metadata_path = results_dir / "agentic_metadata.json"
    
    return results_path, graph_path, metadata_path


def _graph_config_sha256() -> str:
    try:
        workflow_py = PROJECT_ROOT / "src" / "agents" / "workflow.py"
        nodes_py = PROJECT_ROOT / "src" / "agents" / "nodes.py"
        h = hashlib.sha256()
        for p in (workflow_py, nodes_py):
            with p.open("rb") as f:
                for chunk in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(chunk)
        return h.hexdigest()
    except Exception:
        return "unknown"


def _has_api_key(settings, provider: str) -> bool:
    # Handle "provider:model" format
    if ":" in provider:
        provider = provider.split(":", 1)[0]
        
    attr = {
        "openai": "OPENAI_API_KEY",
        "openai_reasoner": "OPENAI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "google": "GOOGLE_API_KEY",
        "groq": "GROQ_API_KEY",
    }.get(provider)
    
    if not attr:
        return False
        
    return bool(getattr(settings, attr, None))


def load_golden_dataset() -> List[Dict]:
    with GOLDEN_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def select_cases(data: List[Dict], case_ids: List[str] | None) -> List[Dict]:
    if case_ids:
        id_set = set(case_ids)
        filtered = [c for c in data if c.get("id") in id_set]
        missing = id_set - {c.get("id") for c in filtered}
        if missing:
            raise ValueError(f"Cases not found in 8_extraction_dataset.json: {missing}")
        return filtered
    return data


def to_predicted_triplets(result: Dict) -> List[Dict]:
    # Use valid facts; can be combined with quarantine.
    return result.get("valid_facts", []) or []


def _canonicalize_facts(facts: List[Dict]) -> List[Dict[str, Any]]:
    """Wrapper for backward compatibility - redirects to shared util."""
    return canonicalize_triplets(facts)


def _flatten_tokens_by_role(tokens_by_role: Dict) -> Dict[str, int]:
    roles = ("extractor", "critic", "parser_fix", "unknown")
    out: Dict[str, int] = {}
    for role in roles:
        role_data = tokens_by_role.get(role) or {}
        out[f"{role}_input_tokens"] = int(role_data.get("input_tokens", 0) or 0)
        out[f"{role}_output_tokens"] = int(role_data.get("output_tokens", 0) or 0)
        out[f"{role}_total_tokens"] = int(role_data.get("total_tokens", 0) or 0)
        out[f"{role}_llm_calls"] = int(role_data.get("llm_calls", 0) or 0)
    return out


def run_case(graph, provider: str, case: Dict, verbose: bool = False) -> Dict:
    # Get tracker state before run
    tracker = get_cost_tracker()
    start_calls_idx = len(tracker.calls)
    start_cost = tracker.total_cost

    result = graph.invoke({"text": case["input_text"], "model_override": provider, "known_facts": []})  # NEW: Initialize known_facts for multi-hop

    expected_triplets = case.get("expected_triplets", []) or []
    raw_facts = result.get("raw_facts", []) or []
    final_facts = result.get("valid_facts", []) or []
    quarantine_facts = result.get("quarantine_facts", []) or []

    expected_triplets_c = _canonicalize_facts(expected_triplets)
    raw_triplets_c = _canonicalize_facts(raw_facts)
    final_triplets_c = _canonicalize_facts(final_facts)

    # Compute all metrics using shared utility
    raw_all_metrics = compute_all_metrics(
        raw_triplets_c,
        expected_triplets_c,
        include_taxonomy=False,  # Don't need taxonomy for raw
    )
    final_all_metrics = compute_all_metrics(
        final_triplets_c,
        expected_triplets_c,
        include_taxonomy=True,  # Need taxonomy for final
    )
    
    raw_metrics = raw_all_metrics["strict_metrics"]
    final_metrics = final_all_metrics["strict_metrics"]
    raw_relaxed_metrics = raw_all_metrics["relaxed_metrics"]
    final_relaxed_metrics = final_all_metrics["relaxed_metrics"]
    final_strict_tax = final_all_metrics["strict_taxonomy"]
    final_relaxed_tax = final_all_metrics["relaxed_taxonomy"]

    if verbose:
        logger.info("--- %s %s ---", provider, case.get("id"))
        logger.info("expected: %s", expected_triplets)
        logger.info("predicted (raw): %s", raw_facts)
        logger.info("predicted (final): %s", final_facts)
        logger.info("quarantine: %s", quarantine_facts)

    # Calculate delta cost and tokens using shared utility
    end_cost = tracker.total_cost
    case_cost = end_cost - start_cost
    token_stats = compute_cost_and_tokens(tracker.calls, start_calls_idx)
    
    # Extract pricing methods used in this case
    new_calls = tracker.calls[start_calls_idx:]
    pricing_methods = {c.get("pricing_method", "unknown") for c in new_calls}
    pricing_str = "|".join(sorted(pricing_methods)) if pricing_methods else "none"
    
    # Extract taxonomy counts
    final_strict_tax_counts = extract_taxonomy_counts(final_strict_tax)
    final_relaxed_tax_counts = extract_taxonomy_counts(final_relaxed_tax)

    extractor_models = sorted({
        c.get("model")
        for c in new_calls
        if c.get("model") and (c.get("pipeline_role") or "unknown") == "extractor"
    })
    critic_models = sorted({
        c.get("model")
        for c in new_calls
        if c.get("model") and (c.get("pipeline_role") or "unknown") == "critic"
    })

    tokens_by_role: Dict[str, Dict[str, int]] = {}
    for c in new_calls:
        role = c.get("pipeline_role") or "unknown"
        if role not in tokens_by_role:
            tokens_by_role[role] = {
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "llm_calls": 0,
            }
        in_tok = int(c.get("input_tokens", 0) or 0)
        out_tok = int(c.get("output_tokens", 0) or 0)
        tokens_by_role[role]["input_tokens"] += in_tok
        tokens_by_role[role]["output_tokens"] += out_tok
        tokens_by_role[role]["total_tokens"] += in_tok + out_tok
        tokens_by_role[role]["llm_calls"] += 1

    return {
        "provider": provider,
        "method": "AGENTIC",  # Add method column for unified schema
        "case_id": case.get("id"),
        "category": case.get("category"),
        "model_used": result.get("model_used"),
        "expected_facts_count": len(expected_triplets),
        "predicted_facts_raw_count": len(raw_facts),
        "predicted_facts_count": len(final_facts),  # Aligned with baseline
        "valid_facts": len(final_facts),
        "predicted_facts_quarantine_count": len(quarantine_facts),
        "quarantine_facts": len(quarantine_facts),
        "raw_graph_precision": raw_metrics["graph_precision"],
        "raw_graph_recall": raw_metrics["graph_recall"],
        "raw_graph_f1": raw_metrics["graph_f1"],
        "final_graph_precision": final_metrics["graph_precision"],
        "final_graph_recall": final_metrics["graph_recall"],
        "final_graph_f1": final_metrics["graph_f1"],
        "graph_precision": final_metrics["graph_precision"],
        "graph_recall": final_metrics["graph_recall"],
        "graph_f1": final_metrics["graph_f1"],
        "match_mode": final_metrics.get("match_mode"),
        # Strict metrics (explicit)
        "strict_graph_precision": final_metrics["graph_precision"],
        "strict_graph_recall": final_metrics["graph_recall"],
        "strict_graph_f1": final_metrics["graph_f1"],
        "strict_tp_count": final_metrics.get("tp"),
        "strict_fp_count": final_metrics.get("fp"),
        "strict_fn_count": final_metrics.get("fn"),
        "strict_match_mode": final_metrics.get("match_mode"),
        "raw_relaxed_1_1_graph_precision": raw_relaxed_metrics["graph_precision"],
        "raw_relaxed_1_1_graph_recall": raw_relaxed_metrics["graph_recall"],
        "raw_relaxed_1_1_graph_f1": raw_relaxed_metrics["graph_f1"],
        "final_relaxed_1_1_graph_precision": final_relaxed_metrics["graph_precision"],
        "final_relaxed_1_1_graph_recall": final_relaxed_metrics["graph_recall"],
        "final_relaxed_1_1_graph_f1": final_relaxed_metrics["graph_f1"],
        "relaxed_1_1_graph_precision": final_relaxed_metrics["graph_precision"],
        "relaxed_1_1_graph_recall": final_relaxed_metrics["graph_recall"],
        "relaxed_1_1_graph_f1": final_relaxed_metrics["graph_f1"],
        "relaxed_1_1_match_mode": final_relaxed_metrics.get("match_mode"),
        # TP/FP/FN counts for compatibility
        "tp_count": final_metrics.get("tp"),
        "fp_count": final_metrics.get("fp"),
        "fn_count": final_metrics.get("fn"),
        "relaxed_1_1_tp_count": final_relaxed_metrics.get("tp"),
        "relaxed_1_1_fp_count": final_relaxed_metrics.get("fp"),
        "relaxed_1_1_fn_count": final_relaxed_metrics.get("fn"),
        "raw_tp": raw_metrics.get("tp"),
        "raw_fp": raw_metrics.get("fp"),
        "raw_fn": raw_metrics.get("fn"),
        "final_tp": final_metrics.get("tp"),
        "final_fp": final_metrics.get("fp"),
        "final_fn": final_metrics.get("fn"),
        "raw_relaxed_tp": raw_relaxed_metrics.get("tp"),
        "raw_relaxed_fp": raw_relaxed_metrics.get("fp"),
        "raw_relaxed_fn": raw_relaxed_metrics.get("fn"),
        "final_relaxed_tp": final_relaxed_metrics.get("tp"),
        "final_relaxed_fp": final_relaxed_metrics.get("fp"),
        "final_relaxed_fn": final_relaxed_metrics.get("fn"),
        "raw_tp_triplets": raw_metrics.get("tp_triplets"),
        "raw_fp_triplets": raw_metrics.get("fp_triplets"),
        "raw_fn_triplets": raw_metrics.get("fn_triplets"),
        "final_tp_triplets": final_metrics.get("tp_triplets"),
        "final_fp_triplets": final_metrics.get("fp_triplets"),
        "final_fn_triplets": final_metrics.get("fn_triplets"),
        "raw_relaxed_tp_triplets": raw_relaxed_metrics.get("tp_triplets"),
        "raw_relaxed_fp_triplets": raw_relaxed_metrics.get("fp_triplets"),
        "raw_relaxed_fn_triplets": raw_relaxed_metrics.get("fn_triplets"),
        "final_relaxed_tp_triplets": final_relaxed_metrics.get("tp_triplets"),
        "final_relaxed_fp_triplets": final_relaxed_metrics.get("fp_triplets"),
        "final_relaxed_fn_triplets": final_relaxed_metrics.get("fn_triplets"),
        "strict_entity_errors": final_strict_tax_counts["entity_errors"],
        "strict_relation_errors": final_strict_tax_counts["relation_errors"],
        "strict_numeric_errors": final_strict_tax_counts["numeric_errors"],
        "strict_other_errors": final_strict_tax_counts["other_errors"],
        "relaxed_entity_errors": final_relaxed_tax_counts["entity_errors"],
        "relaxed_relation_errors": final_relaxed_tax_counts["relation_errors"],
        "relaxed_numeric_errors": final_relaxed_tax_counts["numeric_errors"],
        "relaxed_other_errors": final_relaxed_tax_counts["other_errors"],
        "taxonomy_strict": final_strict_tax.get("counts"),
        "taxonomy_relaxed_1_1": final_relaxed_tax.get("counts"),
        "taxonomy_pairs_strict": final_strict_tax.get("pairs"),
        "taxonomy_pairs_relaxed_1_1": final_relaxed_tax.get("pairs"),
        "expected_triplets": expected_triplets,
        "raw_extracted_graph": raw_facts,
        "extracted_graph": final_facts,
        "quarantine_graph": quarantine_facts,
        "cost_usd": round(case_cost, 6),
        "pricing_source": pricing_str,
        "input_tokens": token_stats["input_tokens"],
        "output_tokens": token_stats["output_tokens"],
        "total_tokens": token_stats["total_tokens"],
        "llm_calls": token_stats["llm_calls"],
        "tracked_models": token_stats["tracked_models"],
        "extractor_models": "|".join(extractor_models) if extractor_models else "",
        "critic_models": "|".join(critic_models) if critic_models else "",
        "tokens_by_role": tokens_by_role,
    }


def main():
    parser = argparse.ArgumentParser(description="Run a quick test on Golden Dataset")
    parser.add_argument("--case-id", nargs="+", help="ID кейсу(ів) з data/8_extraction_dataset.json, space-separated (if not specified, the first case is used)")
    parser.add_argument("--provider", help="LLM provider override (openai|anthropic|google|groq). If not specified — all with available API key")
    parser.add_argument("--critic", help="Override critic LLM (CRITIC_LLM). Format: provider or provider:model")
    parser.add_argument("--critic-threshold", type=float, help="Override critic threshold (CRITIC_THRESHOLD)")
    parser.add_argument("--temperature", type=float, default=0.0, help="LLM temperature (default: 0.0)")
    parser.add_argument("--verbose", action="store_true", help="Print predicted/quarantine for each case")
    args = parser.parse_args()

    setup_logging()

    os.environ["PHARMAREC_LLM_TEMPERATURE"] = str(args.temperature)
    if args.critic:
        os.environ["CRITIC_LLM"] = args.critic
    if args.critic_threshold is not None:
        os.environ["CRITIC_THRESHOLD"] = str(args.critic_threshold)
    get_settings.cache_clear()

    settings = get_settings()
    
    # Generate result paths based on case_id and provider
    results_path, graph_path, metadata_path = _get_result_paths(args.case_id, args.provider)
    results_path.parent.mkdir(parents=True, exist_ok=True)
    
    data = load_golden_dataset()
    cases = select_cases(data, args.case_id)
    graph = create_graph()

    dataset_sha256 = compute_file_sha256(GOLDEN_PATH)
    evaluator_version = get_git_commit(PROJECT_ROOT)
    graph_config_sha256 = _graph_config_sha256()
    critic_model = os.getenv("CRITIC_LLM", getattr(settings, "CRITIC_LLM", None))
    critic_threshold = os.getenv("CRITIC_THRESHOLD", str(getattr(settings, "CRITIC_THRESHOLD", "")))

    # Logic implies 12 models as per new requirement
    
    # Define 12 models from Settings (ordered by category)
    DEFAULT_MODELS = [
        # 1. Flagship (SOTA)
        f"openai:{settings.MODEL_FLAGSHIP_OPENAI}",
        f"anthropic:{settings.MODEL_FLAGSHIP_ANTHROPIC}",
        f"google:{settings.MODEL_FLAGSHIP_GOOGLE}",
        
        # 2. Efficiency (Cost/Speed)
        f"openai:{settings.MODEL_EFFICIENCY_OPENAI}",
        f"anthropic:{settings.MODEL_EFFICIENCY_ANTHROPIC}",
        f"google:{settings.MODEL_EFFICIENCY_GOOGLE}",
        
        # 3. Reasoning & Deep Research
        f"openai_reasoner:{settings.MODEL_REASONING_OPENAI_LOGIC}",
        f"openai_reasoner:{settings.MODEL_REASONING_OPENAI_RESEARCH}",
        f"google:{settings.MODEL_REASONING_GOOGLE_RESEARCH}",
        
        # 4. Sovereign (Open Source / Groq)
        f"groq:{settings.MODEL_SOVEREIGN_OPEN_GPT}",
        f"groq:{settings.MODEL_SOVEREIGN_LLAMA_NEXT}",
        f"groq:{settings.MODEL_SOVEREIGN_LLAMA_STABLE}",
    ]
    
    providers = [args.provider] if args.provider else DEFAULT_MODELS
    rows = []
    provider_costs = {}  # Track costs per provider

    # Collect graph data for JSON export
    graph_results = []

    for provider in providers:
        if not _has_api_key(settings, provider):
            logger.warning("[skip] %s: API key not set", provider)
            continue
        
        logger.info("Running provider: %s...", provider.upper())
        
        # Reset cost tracker for each provider
        reset_cost_tracker()

        is_groq = provider.startswith("groq:")

        for i, case in enumerate(cases):
            if is_groq and i > 0:
                logger.debug("Rate-limit pause 15s for Groq free tier")
                time.sleep(15)

            try:
                row = run_case(graph, provider, case, verbose=args.verbose)
                row["dataset_sha256"] = dataset_sha256
                row["evaluator_version"] = evaluator_version
                row["critic_model"] = critic_model
                row["critic_threshold"] = critic_threshold
                row["graph_config_sha256"] = graph_config_sha256
                rows.append(row)
                
                # Add to graph results
                graph_results.append({
                    "case_id": row["case_id"],
                    "provider": provider,
                    "model_used": row.get("model_used"),
                    "pricing_source": row.get("pricing_source"),
                    "cost_usd": row.get("cost_usd"),
                    "input_tokens": row.get("input_tokens"),
                    "output_tokens": row.get("output_tokens"),
                    "total_tokens": row.get("total_tokens"),
                    "tokens_by_role": row.get("tokens_by_role"),
                    "llm_calls": row.get("llm_calls"),
                    "tracked_models": row.get("tracked_models"),
                    "extractor_models": row.get("extractor_models"),
                    "critic_models": row.get("critic_models"),
                    "expected_triplets": row.get("expected_triplets"),
                    "raw_extracted_graph": row.get("raw_extracted_graph"),
                    "extracted_graph": row.get("extracted_graph"),
                    "quarantine_graph": row.get("quarantine_graph"),
                    "raw_graph_precision": row.get("raw_graph_precision"),
                    "raw_graph_recall": row.get("raw_graph_recall"),
                    "raw_graph_f1": row.get("raw_graph_f1"),
                    "final_graph_precision": row.get("final_graph_precision"),
                    "final_graph_recall": row.get("final_graph_recall"),
                    "final_graph_f1": row.get("final_graph_f1"),
                    "raw_relaxed_1_1_graph_precision": row.get("raw_relaxed_1_1_graph_precision"),
                    "raw_relaxed_1_1_graph_recall": row.get("raw_relaxed_1_1_graph_recall"),
                    "raw_relaxed_1_1_graph_f1": row.get("raw_relaxed_1_1_graph_f1"),
                    "final_relaxed_1_1_graph_precision": row.get("final_relaxed_1_1_graph_precision"),
                    "final_relaxed_1_1_graph_recall": row.get("final_relaxed_1_1_graph_recall"),
                    "final_relaxed_1_1_graph_f1": row.get("final_relaxed_1_1_graph_f1"),
                    "relaxed_1_1_graph_precision": row.get("relaxed_1_1_graph_precision"),
                    "relaxed_1_1_graph_recall": row.get("relaxed_1_1_graph_recall"),
                    "relaxed_1_1_graph_f1": row.get("relaxed_1_1_graph_f1"),
                    "relaxed_1_1_match_mode": row.get("relaxed_1_1_match_mode"),
                    "match_mode": row.get("match_mode"),
                    "raw_tp": row.get("raw_tp"),
                    "raw_fp": row.get("raw_fp"),
                    "raw_fn": row.get("raw_fn"),
                    "final_tp": row.get("final_tp"),
                    "final_fp": row.get("final_fp"),
                    "final_fn": row.get("final_fn"),
                    "raw_relaxed_tp": row.get("raw_relaxed_tp"),
                    "raw_relaxed_fp": row.get("raw_relaxed_fp"),
                    "raw_relaxed_fn": row.get("raw_relaxed_fn"),
                    "final_relaxed_tp": row.get("final_relaxed_tp"),
                    "final_relaxed_fp": row.get("final_relaxed_fp"),
                    "final_relaxed_fn": row.get("final_relaxed_fn"),
                    "raw_tp_triplets": row.get("raw_tp_triplets"),
                    "raw_fp_triplets": row.get("raw_fp_triplets"),
                    "raw_fn_triplets": row.get("raw_fn_triplets"),
                    "final_tp_triplets": row.get("final_tp_triplets"),
                    "final_fp_triplets": row.get("final_fp_triplets"),
                    "final_fn_triplets": row.get("final_fn_triplets"),
                    "raw_relaxed_tp_triplets": row.get("raw_relaxed_tp_triplets"),
                    "raw_relaxed_fp_triplets": row.get("raw_relaxed_fp_triplets"),
                    "raw_relaxed_fn_triplets": row.get("raw_relaxed_fn_triplets"),
                    "final_relaxed_tp_triplets": row.get("final_relaxed_tp_triplets"),
                    "final_relaxed_fp_triplets": row.get("final_relaxed_fp_triplets"),
                    "final_relaxed_fn_triplets": row.get("final_relaxed_fn_triplets"),
                    "taxonomy_strict": row.get("taxonomy_strict"),
                    "taxonomy_relaxed_1_1": row.get("taxonomy_relaxed_1_1"),
                    "taxonomy_pairs_strict": row.get("taxonomy_pairs_strict"),
                    "taxonomy_pairs_relaxed_1_1": row.get("taxonomy_pairs_relaxed_1_1"),
                    "dataset_sha256": dataset_sha256,
                    "evaluator_version": evaluator_version,
                    "critic_model": critic_model,
                    "critic_threshold": critic_threshold,
                    "graph_config_sha256": graph_config_sha256,
                })
                
                logger.info(
                    "[ok] %s %s P=%.2f R=%.2f F1=%.2f Cost=$%.6f Source=%s",
                    provider,
                    row["case_id"],
                    row["graph_precision"],
                    row["graph_recall"],
                    row["graph_f1"],
                    row["cost_usd"],
                    row["pricing_source"],
                )
            except Exception as e:
                logger.exception("[error] %s %s: %s", provider, case.get("id"), e)
        
        # Store provider total cost
        tracker = get_cost_tracker()
        provider_costs[provider] = tracker.total_cost

    # Save CSV
    if rows:
        with graph_path.open("w", encoding="utf-8") as f:
            json.dump(graph_results, f, indent=2, ensure_ascii=False)
        logger.info("[done] graph data saved to %s", graph_path)

        providers_used = sorted({r.get("provider") for r in rows if r.get("provider")})
        tracked_models_used: set[str] = set()
        extractor_models_used: set[str] = set()
        critic_models_used: set[str] = set()
        for r in rows:
            for m in (r.get("tracked_models") or "").split("|"):
                if m:
                    tracked_models_used.add(m)
            for m in (r.get("extractor_models") or "").split("|"):
                if m:
                    extractor_models_used.add(m)
            for m in (r.get("critic_models") or "").split("|"):
                if m:
                    critic_models_used.add(m)

        metadata = {
            "dataset_path": str(GOLDEN_PATH),
            "dataset_sha256": dataset_sha256,
            "evaluator_version": evaluator_version,
            "match_mode": rows[0].get("match_mode") if rows else None,
            "relaxed_match_mode": "relaxed_1_1",
            "critic_model": critic_model,
            "critic_threshold": critic_threshold,
            "graph_config_sha256": graph_config_sha256,
            "providers": providers_used,
            "tracked_models": sorted(tracked_models_used),
            "extractor_models": sorted(extractor_models_used),
            "critic_models": sorted(critic_models_used),
            "use_semantic_env": os.getenv("PHARMAREC_USE_SEMANTIC"),
            "use_deepeval_env": os.getenv("PHARMAREC_USE_DEEPEVAL"),
            "semantic_threshold_env": os.getenv("PHARMAREC_SEMANTIC_THRESHOLD"),
            "results_csv": str(results_path),
            "results_graph_json": str(graph_path),
        }
        with metadata_path.open("w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
        logger.info("[done] metadata saved to %s", metadata_path)

        with results_path.open("w", newline="", encoding="utf-8") as f:
            # Remove excluded fields from CSV
            csv_rows = []
            for r in rows:
                csv_row = {
                    k: v
                    for k, v in r.items()
                    if k
                    not in {
                        "expected_triplets",
                        "raw_extracted_graph",
                        "extracted_graph",
                        "quarantine_graph",
                        "raw_tp_triplets",
                        "raw_fp_triplets",
                        "raw_fn_triplets",
                        "final_tp_triplets",
                        "final_fp_triplets",
                        "final_fn_triplets",
                        "raw_relaxed_tp_triplets",
                        "raw_relaxed_fp_triplets",
                        "raw_relaxed_fn_triplets",
                        "final_relaxed_tp_triplets",
                        "final_relaxed_fp_triplets",
                        "final_relaxed_fn_triplets",
                        "taxonomy_strict",
                        "taxonomy_relaxed_1_1",
                        "taxonomy_pairs_strict",
                        "taxonomy_pairs_relaxed_1_1",
                        "tokens_by_role",
                    }
                }
                csv_row.update(_flatten_tokens_by_role(r.get("tokens_by_role") or {}))
                csv_rows.append(csv_row)
            
            # Use unified CSV schema
            writer = csv.DictWriter(
                f,
                fieldnames=get_agentic_csv_columns(),
            )
            writer.writeheader()
            writer.writerows(csv_rows)
        logger.info("[done] results saved to %s", results_path)
        
        # --- Aggregate metrics per provider ---
        from src.evaluation.metrics import calculate_safety_score, calculate_multihop_score
        
        logger.info("%s", "=" * 60)
        logger.info("AGGREGATE METRICS BY PROVIDER")
        logger.info("%s", "=" * 60)
        
        for provider in providers:
            if not _has_api_key(settings, provider):
                continue
            provider_rows = [r for r in rows if r.get("provider") == provider]
            if not provider_rows:
                continue
            
            avg_p = sum(r["graph_precision"] for r in provider_rows) / len(provider_rows)
            avg_r = sum(r["graph_recall"] for r in provider_rows) / len(provider_rows)
            avg_f1 = sum(r["graph_f1"] for r in provider_rows) / len(provider_rows)
            safety = calculate_safety_score(provider_rows)
            multihop = calculate_multihop_score(provider_rows)
            
            total_cost = provider_costs.get(provider, 0.0)
            
            logger.info("%s", provider.upper())
            logger.info("  Avg Precision: %.2f", avg_p)
            logger.info("  Avg Recall:    %.2f", avg_r)
            logger.info("  Avg F1:        %.2f", avg_f1)
            logger.info("  Safety Score:  %.2f (Hard Negative success rate)", safety)
            logger.info("  Multi-hop:     %.2f (Reasoning success rate)", multihop)
            logger.info("  Total Cost:    $%.6f USD", total_cost)
        
        # Overall cost summary
        total_all_providers = sum(provider_costs.values())
        logger.info("%s", "=" * 60)
        logger.info("TOTAL COST ALL PROVIDERS: $%.6f USD", total_all_providers)
        logger.info("%s", "=" * 60)
    else:
        logger.warning("[warn] no results collected; ensure API keys are set.")


if __name__ == "__main__":
    main()
