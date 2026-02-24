from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.evaluation.normalizer import TripletNormalizer


def classify_errors(
    *,
    expected_triplets: List[Dict[str, Any]],
    predicted_triplets: List[Dict[str, Any]],
    false_positives: List[Dict[str, Any]],
    false_negatives: List[Dict[str, Any]],
    normalizer: TripletNormalizer,
) -> Dict[str, Any]:
    fp_norm = [normalizer.normalize_triplet(t) for t in false_positives]
    fn_norm = [normalizer.normalize_triplet(t) for t in false_negatives]

    used_fp = set()
    counts = {
        "entity_error": 0,
        "relation_error": 0,
        "numeric_error": 0,
        "other_error": 0,
    }
    pairs: List[Dict[str, Any]] = []

    def _candidate_type(p: Dict[str, Any], e: Dict[str, Any]) -> Optional[str]:
        if p.get("relation_norm") == "INVALID_RELATION":
            return "other_error"

        entity_match = p.get("source_norm") == e.get("source_norm") and p.get("target_norm") == e.get("target_norm")
        relation_match = p.get("relation_norm") == e.get("relation_norm")

        if entity_match and not relation_match:
            return "relation_error"

        if entity_match and relation_match:
            if e.get("expected_numeric"):
                if e.get("numeric_norm") is None:
                    return "numeric_error"
                if p.get("numeric_norm") != e.get("numeric_norm"):
                    return "numeric_error"
            return None

        if relation_match and not entity_match:
            return "entity_error"

        return None

    priority = {
        "relation_error": 3,
        "numeric_error": 2,
        "entity_error": 1,
        "other_error": 0,
    }

    for fn_i, e in enumerate(fn_norm):
        best_fp_i: Optional[int] = None
        best_type: Optional[str] = None

        for fp_i, p in enumerate(fp_norm):
            if fp_i in used_fp:
                continue
            t = _candidate_type(p, e)
            if t is None:
                continue
            if best_type is None or priority[t] > priority.get(best_type, 0):
                best_type = t
                best_fp_i = fp_i

        if best_type is None:
            counts["other_error"] += 1
            pairs.append(
                {
                    "expected": false_negatives[fn_i],
                    "predicted": None,
                    "error_type": "other_error",
                    "event": "MISSING_FACT",
                    "notes": "no close predicted candidate",
                }
            )
            continue

        used_fp.add(int(best_fp_i))
        counts[best_type] += 1
        pairs.append(
            {
                "expected": false_negatives[fn_i],
                "predicted": false_positives[int(best_fp_i)],
                "error_type": best_type,
                "event": "MISMATCH_PAIR",
                "notes": None,
            }
        )

    for fp_i, p in enumerate(fp_norm):
        if fp_i in used_fp:
            continue

        counts["other_error"] += 1
        pairs.append(
            {
                "expected": None,
                "predicted": false_positives[fp_i],
                "error_type": "other_error",
                "event": "SPURIOUS_FACT",
                "notes": "no close expected candidate",
            }
        )

    return {
        "counts": counts,
        "pairs": pairs,
    }
