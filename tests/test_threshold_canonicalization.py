"""
Unit tests for threshold canonicalization functions in normalizer.py.

Tests cover:
- Comparator word canonicalization
- eGFR threshold formatting (CASE_C example)
- CrCl threshold formatting
- Edge cases and idempotency
"""

import pytest
from src.evaluation.normalizer import (
    canonicalize_threshold_fact,
    _canonicalize_comparators,
    _canonicalize_egfr_threshold,
    _canonicalize_crcl_threshold,
)


class TestComparatorCanonicalization:
    """Test comparator word to symbol conversion."""
    
    def test_less_than_to_symbol(self):
        """'less than' → '<'"""
        result = _canonicalize_comparators("eGFR less than 25 mL/min")
        assert "less than" not in result.lower()
        assert "<" in result
    
    def test_greater_than_to_symbol(self):
        """'greater than' → '>'"""
        result = _canonicalize_comparators("eGFR greater than 30 mL/min")
        assert "greater than" not in result.lower()
        assert ">" in result
    
    def test_at_least_to_symbol(self):
        """'at least' → '≥'"""
        result = _canonicalize_comparators("value at least 10")
        assert "at least" not in result.lower()
        assert "≥" in result
    
    def test_at_most_to_symbol(self):
        """'at most' → '≤'"""
        result = _canonicalize_comparators("value at most 100")
        assert "at most" not in result.lower()
        assert "≤" in result
    
    def test_case_insensitive(self):
        """Case-insensitive matching"""
        result = _canonicalize_comparators("eGFR LESS THAN 25")
        assert "<" in result
        
        result2 = _canonicalize_comparators("eGFR Less Than 25")
        assert "<" in result2
    
    def test_none_input(self):
        """None input returns None"""
        result = _canonicalize_comparators(None)
        assert result is None
    
    def test_already_canonical(self):
        """Symbols pass through unchanged"""
        result = _canonicalize_comparators("eGFR < 25 mL/min")
        assert result == "eGFR < 25 mL/min"


class TestEGFRCanonicalization:
    """Test eGFR-specific threshold formatting."""
    
    def test_case_c_exact_match(self):
        """CASE_C_001_EN: Non-canonical → canonical format"""
        # Input: what extractor might output
        target = "eGFR less than 25 mL/min/1.73 m2"
        quantitative_value = "< 25 mL/min/1.73 m2"
        
        # Apply canonicalization
        canonical_target, canonical_qv = _canonicalize_egfr_threshold(target, quantitative_value)
        
        # Expected canonical format
        assert canonical_target == "eGFR < 25 mL/min", \
            f"Expected 'eGFR < 25 mL/min', got '{canonical_target}'"
        assert canonical_qv == "eGFR < 25 mL/min/1.73 m2", \
            f"Expected 'eGFR < 25 mL/min/1.73 m2', got '{canonical_qv}'"
    
    def test_egfr_prepends_parameter_to_qv(self):
        """Prepend 'eGFR' to quantitative_value if missing"""
        target = "eGFR < 25 mL/min"
        qv = "< 25 mL/min/1.73 m2"  # Missing "eGFR"
        
        _, canonical_qv = _canonicalize_egfr_threshold(target, qv)
        
        assert canonical_qv.startswith("eGFR"), \
            f"Expected QV to start with 'eGFR', got '{canonical_qv}'"
    
    def test_egfr_adds_body_surface_area_to_qv(self):
        """Add '/1.73 m2' to quantitative_value if missing"""
        target = "eGFR < 25 mL/min/1.73 m2"
        qv = "eGFR < 25 mL/min"  # Missing /1.73 m2
        
        _, canonical_qv = _canonicalize_egfr_threshold(target, qv)
        
        assert "/1.73" in canonical_qv, \
            f"Expected '/1.73' in QV, got '{canonical_qv}'"
    
    def test_egfr_target_no_body_surface_area(self):
        """Target drops '/1.73 m2' (short form)"""
        target = "eGFR < 25 mL/min/1.73 m2"
        qv = "eGFR < 25 mL/min/1.73 m2"
        
        canonical_target, _ = _canonicalize_egfr_threshold(target, qv)
        
        assert "/1.73" not in canonical_target, \
            f"Expected no '/1.73' in target, got '{canonical_target}'"
        assert canonical_target == "eGFR < 25 mL/min"
    
    def test_egfr_creates_qv_if_missing(self):
        """Create quantitative_value from target if None"""
        target = "eGFR < 25 mL/min"
        qv = None
        
        _, canonical_qv = _canonicalize_egfr_threshold(target, qv)
        
        assert canonical_qv is not None
        assert "eGFR" in canonical_qv
        assert "25" in canonical_qv
        assert "/1.73" in canonical_qv
    
    def test_egfr_non_egfr_passes_through(self):
        """Non-eGFR targets pass through unchanged"""
        target = "CrCl < 30 mL/min"
        qv = "CrCl < 30 mL/min"
        
        canonical_target, canonical_qv = _canonicalize_egfr_threshold(target, qv)
        
        assert canonical_target == target
        assert canonical_qv == qv


class TestCrClCanonicalization:
    """Test CrCl-specific threshold formatting."""
    
    def test_crcl_basic(self):
        """CrCl with comparator word"""
        target = "CrCl less than 30 mL/min"
        qv = "< 30 mL/min"
        
        canonical_target, canonical_qv = _canonicalize_crcl_threshold(target, qv)
        
        assert canonical_target == "CrCl < 30 mL/min"
        assert "CrCl" in canonical_qv
        assert "30" in canonical_qv
    
    def test_crcl_prepends_parameter(self):
        """Prepend 'CrCl' to quantitative_value if missing"""
        target = "CrCl > 50 mL/min"
        qv = "> 50 mL/min"  # Missing "CrCl"
        
        _, canonical_qv = _canonicalize_crcl_threshold(target, qv)
        
        assert canonical_qv.startswith("CrCl"), \
            f"Expected QV to start with 'CrCl', got '{canonical_qv}'"
    
    def test_crcl_creates_qv_if_missing(self):
        """Create quantitative_value from target if None"""
        target = "CrCl < 30 mL/min"
        qv = None
        
        _, canonical_qv = _canonicalize_crcl_threshold(target, qv)
        
        assert canonical_qv is not None
        assert "CrCl" in canonical_qv
        assert "30" in canonical_qv


class TestCanonicalizeThresholdFact:
    """Test main canonicalize_threshold_fact function."""
    
    def test_fact_egfr_canonicalization(self):
        """Full fact dict with eGFR threshold"""
        fact = {
            "source": "Dapagliflozin",
            "relation": "CONTRAINDICATED_WITH",
            "target": "eGFR less than 25 mL/min/1.73 m2",
            "context": "initiation",
            "quantitative_value": "< 25 mL/min/1.73 m2",
        }
        
        result = canonicalize_threshold_fact(fact)
        
        assert result["target"] == "eGFR < 25 mL/min"
        assert result["quantitative_value"] == "eGFR < 25 mL/min/1.73 m2"
        # Other fields unchanged
        assert result["source"] == "Dapagliflozin"
        assert result["relation"] == "CONTRAINDICATED_WITH"
        assert result["context"] == "initiation"
    
    def test_fact_crcl_canonicalization(self):
        """Full fact dict with CrCl threshold"""
        fact = {
            "source": "DrugX",
            "relation": "CONTRAINDICATED_WITH",
            "target": "CrCl greater than 30 mL/min",
            "quantitative_value": "> 30 mL/min",
        }
        
        result = canonicalize_threshold_fact(fact)
        
        assert result["target"] == "CrCl > 30 mL/min"
        assert "CrCl" in result["quantitative_value"]
    
    def test_immutability(self):
        """Original fact not modified (returns new dict)"""
        original = {
            "target": "eGFR less than 25 mL/min",
            "quantitative_value": "< 25 mL/min",
        }
        
        result = canonicalize_threshold_fact(original)
        
        # Original unchanged
        assert "less than" in original["target"]
        # Result canonicalized
        assert "<" in result["target"]
        # Different objects
        assert result is not original
    
    def test_non_threshold_fact_passes_through(self):
        """Facts without thresholds pass through with generic comparator canonicalization"""
        fact = {
            "source": "Ivermectin",
            "relation": "DOES_NOT_TREAT",
            "target": "SARS-CoV-2",
            "quantitative_value": None,
        }
        
        result = canonicalize_threshold_fact(fact)
        
        assert result["target"] == "SARS-CoV-2"
        assert result["quantitative_value"] is None
    
    def test_generic_threshold_comparator_canonicalization(self):
        """Non-eGFR/CrCl thresholds get generic comparator canonicalization"""
        fact = {
            "target": "QTc greater than 500 ms",
            "quantitative_value": "QTc > 500 ms",
        }
        
        result = canonicalize_threshold_fact(fact)
        
        # Comparator words replaced
        assert "greater than" not in result["target"].lower()
        assert ">" in result["target"]


class TestIdempotency:
    """Test that canonicalization is idempotent."""
    
    def test_double_canonicalization_egfr(self):
        """Applying canonicalization twice yields same result"""
        fact = {
            "target": "eGFR less than 25 mL/min/1.73 m2",
            "quantitative_value": "< 25 mL/min/1.73 m2",
        }
        
        result1 = canonicalize_threshold_fact(fact)
        result2 = canonicalize_threshold_fact(result1)
        
        assert result1["target"] == result2["target"]
        assert result1["quantitative_value"] == result2["quantitative_value"]
    
    def test_already_canonical_unchanged(self):
        """Already canonical facts pass through"""
        fact = {
            "target": "eGFR < 25 mL/min",
            "quantitative_value": "eGFR < 25 mL/min/1.73 m2",
        }
        
        result = canonicalize_threshold_fact(fact)
        
        assert result["target"] == fact["target"]
        assert result["quantitative_value"] == fact["quantitative_value"]


# Pytest configuration
pytestmark = [
    pytest.mark.unit,
]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
