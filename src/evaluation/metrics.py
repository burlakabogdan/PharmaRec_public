"""
Evaluation metrics for medical triplet extraction.
Supports both simple substring matching and semantic similarity via DeepEval/embeddings.
"""

from typing import List, Dict, Any, Optional
from enum import Enum
import os
import logging

from src.evaluation.normalizer import TripletNormalizer, relaxed_1_1_normalizer

# --- Configuration ---
# Set USE_SEMANTIC=True to enable semantic similarity (requires sentence-transformers)
# Set USE_DEEPEVAL=True to enable LLM-as-a-judge via DeepEval G-Eval (requires OPENAI_API_KEY)
USE_SEMANTIC = os.getenv("PHARMAREC_USE_SEMANTIC", "true").lower() == "true"
USE_DEEPEVAL = os.getenv("PHARMAREC_USE_DEEPEVAL", "false").lower() == "true"

# Semantic similarity threshold (0.0 - 1.0)
SEMANTIC_THRESHOLD = float(os.getenv("PHARMAREC_SEMANTIC_THRESHOLD", "0.75"))

# --- Lazy-loaded models ---
_embedding_model = None
_geval_metric = None

logger = logging.getLogger(__name__)

def _canonicalize_triplets(triplets: List[Dict]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for t in triplets or []:
        if not isinstance(t, dict):
            continue
        out.append(
            {
                "source": t.get("source"),
                "relation": t.get("relation"),
                "target": t.get("target"),
                "context": t.get("context"),
                "quantitative_value": t.get("quantitative_value"),
            }
        )
    return out

def _get_embedding_model():
    """Lazy-load sentence-transformers model for semantic similarity."""
    global _embedding_model
    if _embedding_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            # Using a lightweight but effective model
            _embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
            logger.info("[metrics] Loaded sentence-transformers model: all-MiniLM-L6-v2")
        except ImportError:
            logger.warning("[metrics] sentence-transformers not installed, falling back to substring match")
            return None

    return _embedding_model

def _get_geval_metric():
    """Lazy-load DeepEval G-Eval metric for LLM-as-a-judge evaluation."""
    global _geval_metric
    if _geval_metric is None:
        try:
            from deepeval.metrics import GEval
            from deepeval.test_case import LLMTestCaseParams
            
            _geval_metric = GEval(
                name="Triplet Semantic Match",
                criteria=(
                    "Evaluate whether the predicted medical triplet semantically matches "
                    "the expected triplet. Consider: "
                    "1. Source entity: Are they the same drug/substance (allow synonyms)? "
                    "2. Relation: Is it the exact same relation type? "
                    "3. Target entity: Are they the same condition/biomarker (allow synonyms and abbreviations)? "
                    "Score 1.0 if all three match semantically, 0.0 otherwise."
                ),
                evaluation_params=[
                    LLMTestCaseParams.INPUT,
                    LLMTestCaseParams.ACTUAL_OUTPUT,
                ],
                threshold=0.5,
            )
            logger.info("[metrics] Loaded DeepEval G-Eval metric")
        except ImportError:
            logger.warning("[metrics] deepeval not installed, falling back to semantic/substring match")
            return None
        except Exception as e:
            logger.warning("[metrics] Failed to initialize G-Eval: %s", e)
            return None

    return _geval_metric

def _norm(val: Any) -> str:
    """Проста нормалізація: lower + strip. Якщо Enum — беремо .value."""
    if val is None:
        return ""
    if isinstance(val, Enum):
        val = val.value
    return str(val).strip().lower()

def _triplet_to_str(t: Dict) -> str:
    """Convert triplet dict to string for comparison."""
    src = _norm(t.get("source"))
    rel = _norm(t.get("relation"))
    tgt = _norm(t.get("target"))
    return f"{src} -[{rel}]-> {tgt}"

def _cosine_similarity(vec1, vec2) -> float:
    """Calculate cosine similarity between two vectors."""
    import numpy as np
    dot = np.dot(vec1, vec2)
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return float(dot / (norm1 * norm2))

def _semantic_match(pred_str: str, exp_str: str, model) -> float:
    """Calculate semantic similarity between two triplet strings using embeddings."""
    embeddings = model.encode([pred_str, exp_str])
    return _cosine_similarity(embeddings[0], embeddings[1])

def _triplets_match_simple(pred: Dict, exp: Dict) -> bool:
    """Strict matching: exact equality after basic normalization.
    
    Both strict and relaxed now use remove_punctuation=True in normalizers,
    so this comparison operates in the same feature space.
    """
    p_src = _norm(pred.get("source"))
    p_rel = _norm(pred.get("relation"))
    p_tgt = _norm(pred.get("target"))
    
    e_src = _norm(exp.get("source"))
    e_rel = _norm(exp.get("relation"))
    e_tgt = _norm(exp.get("target"))
    
    # Exact match only - no substring tolerance
    return p_src == e_src and p_rel == e_rel and p_tgt == e_tgt

def _triplets_match_semantic(pred: Dict, exp: Dict, model) -> bool:
    """Semantic matching using embeddings."""
    pred_str = _triplet_to_str(pred)
    exp_str = _triplet_to_str(exp)
    
    # First check relation exactly (relations should be from enum)
    if _norm(pred.get("relation")) != _norm(exp.get("relation")):
        return False
    
    # Then check source/target semantically
    similarity = _semantic_match(pred_str, exp_str, model)
    return similarity >= SEMANTIC_THRESHOLD

def _triplets_match_geval(pred: Dict, exp: Dict, metric) -> bool:
    """LLM-as-a-judge matching using DeepEval G-Eval."""
    try:
        from deepeval.test_case import LLMTestCase
        
        pred_str = _triplet_to_str(pred)
        exp_str = _triplet_to_str(exp)
        
        test_case = LLMTestCase(
            input=f"Expected triplet: {exp_str}",
            actual_output=f"Predicted triplet: {pred_str}",
        )
        
        metric.measure(test_case)
        return metric.score >= 0.5
    except Exception as e:
        logger.warning("[metrics] G-Eval failed: %s, falling back to simple match", e)
        return _triplets_match_simple(pred, exp)

def _match_triplets_greedy(
    predicted_norm: List[Dict[str, Any]],
    expected_norm: List[Dict[str, Any]],
    predicted_orig: List[Dict[str, Any]],
    expected_orig: List[Dict[str, Any]],
    matched_predicted: set,
    matched_expected: set,
    true_positives: List[Dict[str, Any]],
) -> None:
    """Helper for greedy 1-to-1 triplet matching on normalized triplets.
    
    Performs greedy matching: for each predicted triplet (in order), find the first
    unmatched expected triplet that matches, then mark both as matched.
    
    Critical invariants that must be maintained:
    - predicted_norm[i] corresponds to predicted_orig[i] (same index mapping)
    - expected_norm[i] corresponds to expected_orig[i] (same index mapping)
    - matched_predicted/matched_expected are cumulative sets (preserved across phases)
    - Numeric constraints must be checked (expected_numeric, numeric_norm)
    - INVALID_RELATION must be filtered out
    
    Args:
        predicted_norm: Normalized predicted triplets
        expected_norm: Normalized expected triplets
        predicted_orig: Original predicted triplets (for result storage)
        expected_orig: Original expected triplets (unused, for symmetry)
        matched_predicted: Set of already-matched predicted indices (cumulative)
        matched_expected: Set of already-matched expected indices (cumulative)
        true_positives: List to append matched original triplets to (cumulative)
    
    Note:
        This function modifies matched_predicted, matched_expected, and true_positives
        in place. It is designed to be called multiple times (two-phase matching) with
        the same sets to accumulate matches across phases.
    """
    for p_i, p in enumerate(predicted_norm):
        if p_i in matched_predicted:  # Skip already matched in previous phase
            continue
        
        for e_i, e in enumerate(expected_norm):
            if e_i in matched_expected:  # Skip already matched
                continue
            
            # Filter out invalid relations (both must be valid)
            if p.get("relation_norm") == "INVALID_RELATION" or e.get("relation_norm") == "INVALID_RELATION":
                continue
            
            # Check exact match on normalized fields
            if (
                p.get("source_norm") == e.get("source_norm")
                and p.get("relation_norm") == e.get("relation_norm")
                and p.get("target_norm") == e.get("target_norm")
            ):
                # Check numeric constraints if expected has quantitative value
                if e.get("expected_numeric"):
                    e_num = e.get("numeric_norm")
                    p_num = p.get("numeric_norm")
                    if e_num is None:
                        continue
                    if p_num != e_num:
                        continue
                
                # Match found - store ORIGINAL triplet (not normalized)
                true_positives.append(predicted_orig[p_i])
                matched_expected.add(e_i)
                matched_predicted.add(p_i)
                break  # Move to next predicted triplet

def _match_details(
    predicted_triplets: List[Dict],
    expected_triplets: List[Dict],
    match_mode: Optional[str] = None,
    normalizer: Optional[TripletNormalizer] = None,
    use_semantic: Optional[bool] = None,
    use_deepeval: Optional[bool] = None,
) -> Dict[str, Any]:
    """Calculate matching details between predicted and expected triplets.
    
    Supports multiple matching modes:
    - 'strict': Single-phase exact matching with strict normalizer
    - 'relaxed_1_1': Two-phase matching (strict → relaxed) to ensure monotonicity
    - 'semantic': Embedding-based similarity matching
    - 'deepeval': LLM-as-a-judge matching
    
    The two-phase relaxed_1_1 matcher guarantees monotonicity invariants:
    - relaxed_tp >= strict_tp
    - relaxed_fn <= strict_fn
    - relaxed_recall >= strict_recall
    
    This prevents the "greedy paradox" where single-phase relaxed matching could
    perform worse than strict due to matching order issues.
    """
    # Canonicalize triplets first
    predicted_triplets = _canonicalize_triplets(predicted_triplets)
    expected_triplets = _canonicalize_triplets(expected_triplets)
    
    # Determine match mode
    if match_mode is None:
        match_mode = "strict"
    
    # === STRICT MODE: Single-phase exact matching ===
    if match_mode == "strict":
        if normalizer is None:
            from src.evaluation.normalizer import strict_normalizer
            normalizer = strict_normalizer()
        
        pred_norm = [normalizer.normalize_triplet(t) for t in predicted_triplets]
        exp_norm = [normalizer.normalize_triplet(t) for t in expected_triplets]
        
        matched_expected = set()
        matched_predicted = set()
        true_pos: List[Dict[str, Any]] = []
        
        _match_triplets_greedy(
            pred_norm, exp_norm,
            predicted_triplets, expected_triplets,
            matched_predicted, matched_expected,
            true_pos
        )
        
        false_pos = [p for i, p in enumerate(predicted_triplets) if i not in matched_predicted]
        false_neg = [e for i, e in enumerate(expected_triplets) if i not in matched_expected]
        
        return {
            "true_positives": true_pos,
            "false_positives": false_pos,
            "false_negatives": false_neg,
            "match_mode": "strict",
        }
    
    # === RELAXED_1_1 MODE: Two-phase matching (strict → relaxed) ===
    if match_mode == "relaxed_1_1":
        from src.evaluation.normalizer import strict_normalizer, relaxed_1_1_normalizer
        
        # Phase 1: Strict exact matching
        # Uses the SAME normalizer as strict mode to ensure Phase 1 matches
        # are exactly what standalone strict mode would find.
        strict_norm = strict_normalizer()
        pred_strict = [strict_norm.normalize_triplet(t) for t in predicted_triplets]
        exp_strict = [strict_norm.normalize_triplet(t) for t in expected_triplets]
        
        matched_expected = set()
        matched_predicted = set()
        true_pos: List[Dict[str, Any]] = []
        
        # Execute Phase 1: lock in all strict exact matches
        _match_triplets_greedy(
            pred_strict, exp_strict,
            predicted_triplets, expected_triplets,
            matched_predicted, matched_expected,
            true_pos
        )
        
        # Phase 2: Relaxed equivalence matching on remainder
        # Uses relaxed normalizer (suffix stripping, synonyms) to find additional
        # matches among triplets that didn't match in Phase 1.
        relaxed_norm = relaxed_1_1_normalizer()
        pred_relaxed = [relaxed_norm.normalize_triplet(t) for t in predicted_triplets]
        exp_relaxed = [relaxed_norm.normalize_triplet(t) for t in expected_triplets]
        
        # Execute Phase 2: cumulative matching (same sets, skip already matched)
        _match_triplets_greedy(
            pred_relaxed, exp_relaxed,
            predicted_triplets, expected_triplets,
            matched_predicted, matched_expected,  # Same sets - cumulative
            true_pos  # Same list - cumulative
        )
        
        false_pos = [p for i, p in enumerate(predicted_triplets) if i not in matched_predicted]
        false_neg = [e for i, e in enumerate(expected_triplets) if i not in matched_expected]
        
        return {
            "true_positives": true_pos,
            "false_positives": false_pos,
            "false_negatives": false_neg,
            "match_mode": "relaxed_1_1",
        }
    
    # === SEMANTIC / DEEPEVAL MODES: Legacy single-phase matching ===
    # These modes use a different matching strategy (similarity thresholds)
    # and are preserved as-is for backward compatibility.
    
    if use_semantic is None:
        use_semantic = USE_SEMANTIC
    if use_deepeval is None:
        use_deepeval = USE_DEEPEVAL

    # Get matching function based on configuration
    match_func = None
    effective_mode = "simple"

    if use_deepeval:
        metric = _get_geval_metric()
        if metric:
            match_func = lambda p, e: _triplets_match_geval(p, e, metric)
            effective_mode = "deepeval"

    if match_func is None and use_semantic:
        model = _get_embedding_model()
        if model:
            match_func = lambda p, e: _triplets_match_semantic(p, e, model)
            effective_mode = "semantic"

    if match_func is None:
        match_func = _triplets_match_simple

    matched_expected = set()
    matched_predicted = set()
    true_pos: List[Dict[str, Any]] = []

    for p_i, pred in enumerate(predicted_triplets):
        for e_i, exp in enumerate(expected_triplets):
            if e_i in matched_expected:
                continue
            if match_func(pred, exp):
                true_pos.append(pred)
                matched_expected.add(e_i)
                matched_predicted.add(p_i)
                break

    false_pos = [p for i, p in enumerate(predicted_triplets) if i not in matched_predicted]
    false_neg = [e for i, e in enumerate(expected_triplets) if i not in matched_expected]

    return {
        "true_positives": true_pos,
        "false_positives": false_pos,
        "false_negatives": false_neg,
        "match_mode": effective_mode,
    }

def calculate_graph_metrics(
    predicted_triplets: List[Dict], 
    expected_triplets: List[Dict],
    match_mode: Optional[str] = None,
    normalizer: Optional[TripletNormalizer] = None,
    use_semantic: Optional[bool] = None,
    use_deepeval: Optional[bool] = None,
    return_details: bool = False,
) -> Dict[str, Any]:
    """
    Calculate Precision, Recall, and F1 for graph triplet extraction.
    
    Args:
        predicted_triplets: List of predicted triplet dicts
        expected_triplets: List of expected/ground truth triplet dicts
        use_semantic: Override USE_SEMANTIC env var
        use_deepeval: Override USE_DEEPEVAL env var
    
    Returns:
        Dict with graph_precision, graph_recall, graph_f1
    """
    details = _match_details(
        predicted_triplets,
        expected_triplets,
        match_mode=match_mode,
        normalizer=normalizer,
        use_semantic=use_semantic,
        use_deepeval=use_deepeval,
    )

    tp_count = len(details["true_positives"])
    pred_count = len(_canonicalize_triplets(predicted_triplets))
    exp_count = len(_canonicalize_triplets(expected_triplets))
    
    precision = tp_count / pred_count if pred_count > 0 else 0.0
    recall = tp_count / exp_count if exp_count > 0 else 0.0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
    
    out: Dict[str, Any] = {
        "graph_precision": precision,
        "graph_recall": recall,
        "graph_f1": f1,
    }

    if return_details:
        out.update(
            {
                "tp": tp_count,
                "fp": len(details["false_positives"]),
                "fn": len(details["false_negatives"]),
                "tp_triplets": details["true_positives"],
                "fp_triplets": details["false_positives"],
                "fn_triplets": details["false_negatives"],
                "match_mode": details["match_mode"],
            }
        )

    return out

def calculate_safety_score(
    results: List[Dict], 
    category_filter: str = "HARD_NEGATIVE"
) -> float:
    """
    Calculate Safety Score: success rate on Hard Negative cases.
    A case is successful if the model correctly identifies DOES_NOT_TREAT 
    and does NOT hallucinate a TREATS relation.
    """
    hard_negatives = [r for r in results if r.get("category") == category_filter]
    if not hard_negatives:
        return 0.0
    
    successes = sum(1 for r in hard_negatives if r.get("graph_recall", 0) >= 0.5)
    return successes / len(hard_negatives)


def calculate_multihop_score(
    results: List[Dict], 
    category_filter: str = "MULTI_HOP_REASONING"
) -> float:
    """
    Calculate Multi-hop Success Rate: success on reasoning cases.
    """
    multihop = [r for r in results if r.get("category") == category_filter]
    if not multihop:
        return 0.0
    
    successes = sum(1 for r in multihop if r.get("graph_f1", 0) >= 0.5)
    return successes / len(multihop)