"""
Shared utilities for evaluation scripts.

This module contains common functions used by both baseline and agentic
evaluation scripts to eliminate code duplication.
"""

import hashlib
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.evaluation.metrics import calculate_graph_metrics
from src.evaluation.normalizer import relaxed_1_1_normalizer, strict_normalizer
from src.evaluation.taxonomy import classify_errors


def compute_file_sha256(path: Path) -> str:
    """
    Calculate SHA256 hash of a file.
    
    Args:
        path: Path to the file
        
    Returns:
        Hexadecimal SHA256 hash string
    """
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def get_git_commit(project_root: Path) -> str:
    """
    Get current Git commit hash.
    
    Args:
        project_root: Root directory of the Git repository
        
    Returns:
        Git commit hash or "unknown" if not available
    """
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=str(project_root),
            stderr=subprocess.STDOUT,
            text=True,
        )
        return (out or "").strip()
    except Exception:
        return "unknown"


def canonicalize_triplets(triplets: List[Dict]) -> List[Dict[str, str]]:
    """
    Normalize triplets to consistent format.
    
    Converts triplets to a standardized dictionary format with string values.
    Handles enum relations by extracting their .value attribute.
    
    Args:
        triplets: List of triplet dictionaries
        
    Returns:
        List of normalized triplet dictionaries
    """
    out: List[Dict[str, str]] = []
    for t in triplets or []:
        if not isinstance(t, dict):
            continue
        rel = t.get("relation")
        if hasattr(rel, "value"):
            rel = rel.value
        out.append(
            {
                "source": str(t.get("source") or ""),
                "relation": str(rel or ""),
                "target": str(t.get("target") or ""),
                "context": str(t.get("context") or ""),
                "quantitative_value": (
                    str(t.get("quantitative_value")) 
                    if t.get("quantitative_value") is not None 
                    else None
                ),
            }
        )
    return out


def compute_all_metrics(
    predicted_triplets: List[Dict],
    expected_triplets: List[Dict],
    *,
    include_taxonomy: bool = True,
) -> Dict[str, Any]:
    """
    Compute all metrics (strict, relaxed, taxonomy) in one call.
    
    Args:
        predicted_triplets: List of predicted triplet dictionaries
        expected_triplets: List of expected/ground truth triplet dictionaries
        include_taxonomy: Whether to include error taxonomy classification
        
    Returns:
        Dictionary containing:
            - strict_metrics: Precision, Recall, F1 with strict matching
            - relaxed_metrics: Precision, Recall, F1 with relaxed_1_1 matching
            - strict_taxonomy: Error classification for strict mode (if enabled)
            - relaxed_taxonomy: Error classification for relaxed mode (if enabled)
    """
    # Compute strict metrics
    strict_metrics = calculate_graph_metrics(
        predicted_triplets,
        expected_triplets,
        use_semantic=False,
        use_deepeval=False,
        return_details=True,
    )
    
    # Compute relaxed metrics
    relaxed_norm = relaxed_1_1_normalizer()
    relaxed_metrics = calculate_graph_metrics(
        predicted_triplets,
        expected_triplets,
        match_mode="relaxed_1_1",
        normalizer=relaxed_norm,
        return_details=True,
    )
    
    result = {
        "strict_metrics": strict_metrics,
        "relaxed_metrics": relaxed_metrics,
    }
    
    # Optionally compute error taxonomy
    if include_taxonomy:
        strict_tax = classify_errors(
            expected_triplets=expected_triplets,
            predicted_triplets=predicted_triplets,
            false_positives=strict_metrics.get("fp_triplets") or [],
            false_negatives=strict_metrics.get("fn_triplets") or [],
            normalizer=strict_normalizer(),
        )
        
        relaxed_tax = classify_errors(
            expected_triplets=expected_triplets,
            predicted_triplets=predicted_triplets,
            false_positives=relaxed_metrics.get("fp_triplets") or [],
            false_negatives=relaxed_metrics.get("fn_triplets") or [],
            normalizer=relaxed_norm,
        )
        
        result["strict_taxonomy"] = strict_tax
        result["relaxed_taxonomy"] = relaxed_tax
    
    return result


def compute_cost_and_tokens(
    tracker_calls: List[Dict],
    start_idx: int = 0,
) -> Dict[str, Any]:
    """
    Extract cost, tokens, and models from tracker calls.
    
    Args:
        tracker_calls: List of cost tracker call records
        start_idx: Starting index to compute delta from
        
    Returns:
        Dictionary containing:
            - input_tokens: Total input tokens
            - output_tokens: Total output tokens
            - total_tokens: Sum of input + output tokens
            - llm_calls: Number of LLM calls
            - tracked_models: Pipe-separated list of unique models used
            - pricing_methods: Pipe-separated list of pricing methods used (optional)
    """
    new_calls = tracker_calls[start_idx:]
    
    input_tokens = sum(int(c.get("input_tokens", 0) or 0) for c in new_calls)
    output_tokens = sum(int(c.get("output_tokens", 0) or 0) for c in new_calls)
    total_tokens = input_tokens + output_tokens
    
    tracked_models = sorted({c.get("model") for c in new_calls if c.get("model")})
    
    result = {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "llm_calls": len(new_calls),
        "tracked_models": "|".join(tracked_models) if tracked_models else "",
    }
    
    # Add pricing methods if available
    pricing_methods = {c.get("pricing_method", "unknown") for c in new_calls}
    if pricing_methods:
        result["pricing_methods"] = "|".join(sorted(pricing_methods))
    
    return result


def extract_taxonomy_counts(taxonomy_result: Optional[Dict]) -> Dict[str, int]:
    """
    Extract error counts from taxonomy classification result.
    
    Args:
        taxonomy_result: Result from classify_errors function
        
    Returns:
        Dictionary with error counts:
            - entity_errors
            - relation_errors
            - numeric_errors
            - other_errors
    """
    if not taxonomy_result:
        return {
            "entity_errors": 0,
            "relation_errors": 0,
            "numeric_errors": 0,
            "other_errors": 0,
        }
    
    counts = taxonomy_result.get("counts") or {}
    return {
        "entity_errors": int(counts.get("entity_error", 0) or 0),
        "relation_errors": int(counts.get("relation_error", 0) or 0),
        "numeric_errors": int(counts.get("numeric_error", 0) or 0),
        "other_errors": int(counts.get("other_error", 0) or 0),
    }
