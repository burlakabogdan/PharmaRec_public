import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from src.core.ontology import RelationType


@dataclass(frozen=True)
class NormalizerConfig:
    remove_punctuation: bool = True
    strip_level_suffix: bool = True
    strip_medical_suffixes: bool = True  # Renamed from allow_virus_suffix_equivalence
    ignore_per_1_73_m2: bool = False
    enable_synonyms: bool = True


def _collapse_spaces(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _basic_text_norm(s: str) -> str:
    return _collapse_spaces(str(s or "").strip().lower())


def _alnum_space_norm(s: str) -> str:
    s = _basic_text_norm(s)
    s = re.sub(r"[\"'`“”‘’]", " ", s)
    s = re.sub(r"[()\[\]{}]", " ", s)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return _collapse_spaces(s)



# Updated regex to recognize both comparator words and symbols
_NUMERIC_RE = re.compile(
    r"(?P<metric>.+?)\s*(?P<comp><=|>=|<|>|less than|greater than|at least|at most)\s*(?P<num>\d+(?:\.\d+)?)\s*(?P<unit>.+)",
    re.IGNORECASE,
)



def _normalize_unit(unit_raw: str) -> Tuple[str, bool]:
    u = _basic_text_norm(unit_raw)
    u = u.replace(" ", "")
    per_1_73 = False
    if "/1.73m2" in u or "/1.73m^2" in u:
        per_1_73 = True
        u = u.replace("/1.73m2", "").replace("/1.73m^2", "")
    return u, per_1_73


def parse_numeric_constraint(text: Optional[str]) -> Optional[Dict[str, Any]]:
    if not text:
        return None

    s = str(text).strip()
    m = _NUMERIC_RE.match(s)
    if not m:
        return None

    metric_raw = m.group("metric") or ""
    comp = m.group("comp")
    num = m.group("num")
    unit_raw = m.group("unit") or ""

    try:
        value = float(num)
    except Exception:
        return None

    unit_norm, per_1_73 = _normalize_unit(unit_raw)

    return {
        "metric_raw": metric_raw.strip(),
        "comp": comp,
        "value": value,
        "unit_norm": unit_norm,
        "per_1_73_m2": per_1_73,
    }


def _canonicalize_comparators(text: str) -> str:
    """
    Replace comparator words with canonical symbols.
    
    Replacements:
    - "less than" → "<"
    - "greater than" → ">"
    - "at least" → "≥"
    - "at most" → "≤"
    
    Args:
        text: Input text potentially containing comparator words
        
    Returns:
        Text with comparator words replaced by symbols
    """
    if not text:
        return text
    
    # Case-insensitive replacements (order matters: longest first)
    result = text
    result = re.sub(r'\bless\s+than\b', '<', result, flags=re.IGNORECASE)
    result = re.sub(r'\bgreater\s+than\b', '>', result, flags=re.IGNORECASE)
    result = re.sub(r'\bat\s+least\b', '≥', result, flags=re.IGNORECASE)
    result = re.sub(r'\bat\s+most\b', '≤', result, flags=re.IGNORECASE)
    
    # Collapse multiple spaces that may have been left
    result = _collapse_spaces(result)
    
    return result


def _canonicalize_egfr_threshold(
    target: str, 
    quantitative_value: Optional[str]
) -> Tuple[str, Optional[str]]:
    """
    Canonicalize eGFR threshold to standard format.
    
    Rules:
    - target: "eGFR < {value} mL/min" (short form, drop "/1.73 m2")
    - quantitative_value: "eGFR < {value} mL/min/1.73 m2" (full form, prepend "eGFR" if missing)
    
    Args:
        target: Target field from fact
        quantitative_value: Quantitative value field from fact
        
    Returns:
        Tuple of (canonicalized_target, canonicalized_quantitative_value)
    """
    if not target or "egfr" not in target.lower():
        return target, quantitative_value
    
    # Apply comparator canonicalization first
    target = _canonicalize_comparators(target)
    if quantitative_value:
        quantitative_value = _canonicalize_comparators(quantitative_value)
    
    # Parse target to extract threshold
    parsed = parse_numeric_constraint(target)
    if not parsed:
        return target, quantitative_value
    
    comp = parsed["comp"]
    value = parsed["value"]
    
    # Canonicalize comparator symbol if it was a word
    if comp.lower() in ("less than", "at most"):
        comp = "<" if comp.lower() == "less than" else "≤"
    elif comp.lower() in ("greater than", "at least"):
        comp = ">" if comp.lower() == "greater than" else "≥"
    
    # Canonicalize target: short form without /1.73 m2
    canonical_target = f"eGFR {comp} {int(value) if value == int(value) else value} mL/min"
    
    # Canonicalize quantitative_value: full form with /1.73 m2
    if quantitative_value:
        # Check if it already contains "eGFR"
        if "egfr" not in quantitative_value.lower():
            # Prepend parameter name
            canonical_qv = f"eGFR {quantitative_value}"
        else:
            canonical_qv = quantitative_value
        
        # Ensure /1.73 m2 is present
        if "/1.73" not in canonical_qv:
            canonical_qv = f"{canonical_qv}/1.73 m2"
    else:
        # Create from target if missing
        canonical_qv = f"eGFR {comp} {int(value) if value == int(value) else value} mL/min/1.73 m2"
    
    return canonical_target, canonical_qv


def _canonicalize_crcl_threshold(
    target: str,
    quantitative_value: Optional[str]
) -> Tuple[str, Optional[str]]:
    """
    Canonicalize CrCl threshold to standard format.
    
    Rules:
    - target: "CrCl < {value} mL/min" (standard form)
    - quantitative_value: "CrCl < {value} mL/min" (prepend "CrCl" if missing)
    
    Args:
        target: Target field from fact
        quantitative_value: Quantitative value field from fact
        
    Returns:
        Tuple of (canonicalized_target, canonicalized_quantitative_value)
    """
    if not target or "crcl" not in target.lower():
        return target, quantitative_value
    
    # Apply comparator canonicalization first
    target = _canonicalize_comparators(target)
    if quantitative_value:
        quantitative_value = _canonicalize_comparators(quantitative_value)
    
    # Parse target to extract threshold
    parsed = parse_numeric_constraint(target)
    if not parsed:
        return target, quantitative_value
    
    comp = parsed["comp"]
    value = parsed["value"]
    
    # Canonicalize comparator symbol if it was a word
    if comp.lower() in ("less than", "at most"):
        comp = "<" if comp.lower() == "less than" else "≤"
    elif comp.lower() in ("greater than", "at least"):
        comp = ">" if comp.lower() == "greater than" else "≥"
    
    # Canonicalize target
    canonical_target = f"CrCl {comp} {int(value) if value == int(value) else value} mL/min"
    
    # Canonicalize quantitative_value
    if quantitative_value:
        # Check if it already contains "CrCl"
        if "crcl" not in quantitative_value.lower():
            # Prepend parameter name
            canonical_qv = f"CrCl {quantitative_value}"
        else:
            canonical_qv = quantitative_value
    else:
        # Create from target if missing
        canonical_qv = f"CrCl {comp} {int(value) if value == int(value) else value} mL/min"
    
    return canonical_target, canonical_qv


def canonicalize_threshold_fact(fact: Dict[str, Any]) -> Dict[str, Any]:
    """
    Canonicalize threshold-based facts to standard format.
    
    This function applies deterministic normalization to fact dictionaries,
    ensuring consistent comparator symbols and parameter-specific formatting
    for eGFR and CrCl thresholds.
    
    Transformations:
    1. Comparator words → symbols ("less than" → "<", etc.)
    2. eGFR thresholds:
       - target: "eGFR < 25 mL/min" (short form)
       - quantitative_value: "eGFR < 25 mL/min/1.73 m2" (full form)
    3. CrCl thresholds:
       - target: "CrCl < 30 mL/min"
       - quantitative_value: "CrCl < 30 mL/min" (prepend parameter if missing)
    
    Args:
        fact: Fact dictionary with fields: source, relation, target, 
              quantitative_value, context, etc.
              
    Returns:
        New fact dictionary with canonicalized threshold fields.
        Original fact is not modified (immutable operation).
    """
    # Create shallow copy to avoid modifying original
    result = fact.copy()
    
    target = result.get("target")
    qv = result.get("quantitative_value")
    
    if not target:
        return result
    
    # Apply parameter-specific canonicalization
    if "egfr" in str(target).lower():
        canonical_target, canonical_qv = _canonicalize_egfr_threshold(str(target), qv)
        result["target"] = canonical_target
        result["quantitative_value"] = canonical_qv
    elif "crcl" in str(target).lower():
        canonical_target, canonical_qv = _canonicalize_crcl_threshold(str(target), qv)
        result["target"] = canonical_target
        result["quantitative_value"] = canonical_qv
    else:
        # Generic comparator canonicalization for other thresholds
        result["target"] = _canonicalize_comparators(str(target))
        if qv:
            result["quantitative_value"] = _canonicalize_comparators(str(qv))
    
    return result





# Blocklist of generic/anatomical prefixes where " infection" should be preserved.
# These represent the condition itself (e.g. "skin infection"), not the causative agent.
_GENERIC_INFECTION_PREFIXES = {
    # Anatomical sites
    "urinary/tract", "urinary tract", "respiratory tract", "gastrointestinal", "skin", "soft tissue",
    "lung", "kidney", "liver", "brain", "blood", "eye", "ear", "wound", "surgical site",
    "heart", "bone", "joint", "pelvic", "abdominal", "sytemic", "bloodstream",
    # General types
    "bacterial", "viral", "fungal", "parasitic", "microbial", "yeast",
    # Adjectives/Severity
    "acute", "chronic", "severe", "mild", "recurrent",
    "secondary", "primary", "systemic", "local",
    "complicated", "uncomplicated",
    "community-acquired", "hospital-acquired", "nosocomial",
}


def canonicalize_pathogen_target(fact: Dict[str, Any]) -> Dict[str, Any]:
    """
    Canonicalize pathogen targets by stripping ' infection' suffix for specific organisms.
    
    Rule:
    If target ends with " infection":
      - If prefix is in _GENERIC_INFECTION_PREFIXES (anatomical/generic) -> Keep as is.
      - Otherwise -> Strip " infection" (assume it matches the organism name).
      
    Example:
      - "SARS-CoV-2 infection" -> "SARS-CoV-2"
      - "Urinary tract infection" -> "Urinary tract infection" (unchanged)
      
    Args:
        fact: Fact dictionary.
        
    Returns:
        New fact dictionary with canonicalized target.
    """
    result = fact.copy()
    target = str(result.get("target") or "")
    
    # Check for " infection" suffix (case-insensitive match for suffix)
    if target.lower().endswith(" infection"):
        # exact suffix length is 10 (" infection")
        prefix = target[:-10].strip()
        
        # Check if prefix is generic/anatomical (case-insensitive check)
        if prefix.lower() in _GENERIC_INFECTION_PREFIXES:
            return result
            
        # Also check for " infection" preceeded by specialized separators if needed, 
        # but for now, simple suffix stripping for pathogens.
        
        # Heuristic: If it's not generic, we assume it's a pathogen (e.g. "SARS-CoV-2", "Candida", "H. pylori")
        # and we want the organism name as the target.
        result["target"] = prefix
        
    return result


class TripletNormalizer:

    def __init__(
        self,
        *,
        config: NormalizerConfig,
        synonyms_path: Optional[Path] = None,
    ) -> None:
        self.config = config
        self._syn_map: Dict[str, str] = {}

        if self.config.enable_synonyms:
            if synonyms_path is None:
                synonyms_path = Path(__file__).resolve().parents[1] / "resources" / "synonyms_min.json"
            self._syn_map = self._load_synonyms_map(synonyms_path)

    @staticmethod
    def _load_synonyms_map(path: Path) -> Dict[str, str]:
        if not path.exists():
            return {}

        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return {}

        out: Dict[str, str] = {}
        for canonical_key, variants in data.items():
            if not canonical_key:
                continue
            terms = [canonical_key]
            if isinstance(variants, list):
                terms.extend([v for v in variants if isinstance(v, str)])

            for t in terms:
                out[_alnum_space_norm(t)] = canonical_key

        return out

    def normalize_relation(self, relation: Any) -> str:
        rel = relation
        if hasattr(rel, "value"):
            rel = getattr(rel, "value")
        rel_s = str(rel or "").strip().upper()
        if rel_s in {r.value for r in RelationType}:
            return rel_s
        return "INVALID_RELATION"

    def normalize_entity(self, text: Any) -> str:
        s = _alnum_space_norm(text) if self.config.remove_punctuation else _basic_text_norm(text)

        if self.config.strip_level_suffix:
            if s.endswith(" levels"):
                s = s[: -len(" levels")]
            elif s.endswith(" level"):
                s = s[: -len(" level")]
            s = s.strip()

        if self.config.strip_medical_suffixes:
            # Strip common medical suffixes to enable equivalence
            # e.g., "SARS-CoV-2" vs "SARS-CoV-2 infection"
            medical_suffixes = ["virus", "infection", "disease", "syndrome", "disorder", "condition", "illness"]
            for suffix in medical_suffixes:
                if s.endswith(f" {suffix}"):
                    s = s[:-len(f" {suffix}")].strip()
                    break  # Only strip one suffix

        if self._syn_map:
            key = self._syn_map.get(_alnum_space_norm(s))
            if key:
                return _alnum_space_norm(key)

        return s

    def normalize_numeric(self, numeric: Optional[Dict[str, Any]]) -> Optional[Tuple[str, float, str, bool]]:
        if not numeric:
            return None

        comp = str(numeric.get("comp") or "")
        value = numeric.get("value")
        unit_norm = str(numeric.get("unit_norm") or "")
        per_1_73 = bool(numeric.get("per_1_73_m2"))

        if value is None:
            return None

        try:
            value_f = float(value)
        except Exception:
            return None

        if self.config.ignore_per_1_73_m2:
            per_1_73 = False

        return (comp, value_f, unit_norm, per_1_73)

    def normalize_triplet(self, triplet: Dict[str, Any]) -> Dict[str, Any]:
        source = triplet.get("source")
        relation = triplet.get("relation")

        qv = triplet.get("quantitative_value")
        target = triplet.get("target")
        context = triplet.get("context")

        numeric = parse_numeric_constraint(qv) or parse_numeric_constraint(target) or parse_numeric_constraint(context)

        target_metric = target
        if numeric and numeric.get("metric_raw"):
            target_metric = numeric.get("metric_raw")

        out = {
            "source_norm": self.normalize_entity(source),
            "relation_norm": self.normalize_relation(relation),
            "target_norm": self.normalize_entity(target_metric),
            "expected_numeric": bool(qv) or bool(parse_numeric_constraint(target)) or bool(parse_numeric_constraint(context)),
            "numeric_norm": self.normalize_numeric(numeric),
        }
        return out


def strict_normalizer() -> TripletNormalizer:
    """Create strict normalizer with unified normalization but no equivalences."""
    return TripletNormalizer(
        config=NormalizerConfig(
            remove_punctuation=True,  # Changed from False - unified with relaxed
            strip_level_suffix=False,
            strip_medical_suffixes=False,  # No suffix stripping in strict
            ignore_per_1_73_m2=False,
            enable_synonyms=False,
        )
    )


def relaxed_1_1_normalizer() -> TripletNormalizer:
    """Create relaxed normalizer with suffix stripping and synonym support."""
    return TripletNormalizer(config=NormalizerConfig())  # All equivalences enabled by default
