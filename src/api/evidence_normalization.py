from src.evaluation.normalizer import canonicalize_threshold_fact


def normalize_candidate_drugs_evidence(candidate_drugs: list[dict]) -> list[dict]:
    """
    Normalize evidence facts in candidate drugs response.
    
    Applies:
    1. Relation defaults (supporting_facts → TREATS, contraindications → CONTRAINDICATED_WITH)
    2. Threshold canonicalization (comparator words → symbols, eGFR/CrCl formatting)
    """
    for c in candidate_drugs or []:
        # Normalize supporting facts
        for item in c.get("supporting_facts", []) or []:
            if isinstance(item, dict):
                item.setdefault("relation", "TREATS")
                # Apply threshold canonicalization
                canonicalized = canonicalize_threshold_fact(item)
                item.update(canonicalized)
        
        # Normalize contraindications
        for item in c.get("contraindications", []) or []:
            if isinstance(item, dict):
                item.setdefault("relation", "CONTRAINDICATED_WITH")
                # Apply threshold canonicalization
                canonicalized = canonicalize_threshold_fact(item)
                item.update(canonicalized)

    return candidate_drugs
