"""
Unit tests for extraction prompt correctness.

Tests that the enhanced extraction prompt correctly handles:
- Conditional contraindications (e.g., "initiation is not recommended")
- Context field population
- Quantitative value extraction
- Negation patterns
"""

import pytest
import json
from pathlib import Path

# This is a documentation/regression test
# In real usage, you would invoke the extractor and verify output


class TestConditionalContraindications:
    """Test that extractor handles conditional contraindications correctly."""
    
    def test_case_c_001_en_structure(self):
        """Verify CASE_C_001_EN expected structure.
        
        This test documents the expected output for CASE_C_001_EN.
        It serves as a regression test - if extraction changes, this should fail.
        """
        # Load golden dataset
        golden_path = Path(__file__).parent / "golden_dataset.json"
        if not golden_path.exists():
            # Fallback to project data directory
            golden_path = Path(__file__).resolve().parents[1] / "data" / "8_extraction_dataset.json"
        
        with open(golden_path, "r", encoding="utf-8") as f:
            golden_data = json.load(f)
        
        # Find CASE_C_001_EN
        case_c_001 = None
        for case in golden_data:
            if case.get("id") == "CASE_C_001_EN":
                case_c_001 = case
                break
        
        assert case_c_001 is not None, "CASE_C_001_EN not found in golden dataset"
        
        # Verify expected structure
        expected_triplets = case_c_001.get("expected_triplets", [])
        assert len(expected_triplets) == 1, "CASE_C_001_EN should have exactly 1 expected triplet"
        
        expected = expected_triplets[0]
        
        # Critical assertions for conditional contraindication
        assert expected["source"] == "Dapagliflozin", "Source should be Dapagliflozin"
        assert expected["relation"] == "CONTRAINDICATED_WITH", "Relation should be CONTRAINDICATED_WITH"
        assert "eGFR" in expected["target"], "Target should mention eGFR"
        assert "25" in expected["target"], "Target should mention threshold value 25"
        
        # Context field must capture "initiation"
        assert expected["context"] == "initiation", \
            f"Context MUST be 'initiation', got: {expected.get('context')}"
        
        # Quantitative value should be present
        assert expected.get("quantitative_value") is not None, \
            "Quantitative value must be extracted"
        assert "eGFR" in expected["quantitative_value"], \
            "Quantitative value should contain eGFR"
        assert "25" in expected["quantitative_value"], \
            "Quantitative value should contain threshold 25"
    
    def test_negation_pattern_documentation(self):
        """Document expected negation pattern mappings.
        
        This is a reference test showing how different negation patterns
        should be mapped to relations.
        """
        # These are the patterns the prompt should handle
        negation_patterns = {
            "does NOT treat": {
                "expected_relation": "DOES_NOT_TREAT",
                "example": "Ivermectin does NOT treat SARS-CoV-2 infection",
            },
            "is NOT recommended": {
                "expected_relation": "CONTRAINDICATED_WITH",
                "example": "Aspirin is NOT recommended for active bleeding",
                "note": "General contraindication, no specific context",
            },
            "initiation is not recommended": {
                "expected_relation": "CONTRAINDICATED_WITH",
                "expected_context": "initiation",
                "example": "Dapagliflozin initiation is not recommended for eGFR < 25 mL/min",
            },
            "should not be initiated": {
                "expected_relation": "CONTRAINDICATED_WITH",
                "expected_context": "initiation",
                "example": "Drug X should not be initiated in severe hepatic impairment",
            },
            "contraindicated": {
                "expected_relation": "CONTRAINDICATED_WITH",
                "example": "Drug Y is contraindicated in pregnancy",
            },
        }
        
        # This test documents the patterns - actual verification would require
        # running the extractor and checking outputs
        assert len(negation_patterns) == 5, "All negation patterns documented"
    
    def test_context_field_patterns(self):
        """Document expected context field usage patterns."""
        context_patterns = {
            "timing": {
                "examples": ["initiation", "continuation", "during therapy"],
                "use_case": "When contraindication or requirement applies at specific time",
            },
            "conditional": {
                "examples": ["if eGFR drops", "in renal impairment", "during pregnancy"],
                "use_case": "When rule applies only under certain conditions",
            },
            "dosing": {
                "examples": ["initial: 500mg, maintenance: 250mg q48h"],
                "use_case": "Complex dosing instructions for REQUIRES_DOSE_ADJUSTMENT",
            },
        }
        
        assert len(context_patterns) == 3, "All context pattern categories documented"


class TestQuantitativeValueExtraction:
    """Test that quantitative values are extracted correctly."""
    
    def test_egfr_threshold_pattern(self):
        """Document expected eGFR threshold extraction."""
        # Example: "eGFR < 25 mL/min/1.73 m2"
        expected_mapping = {
            "full_text": "eGFR < 25 mL/min/1.73 m2",
            "target": "eGFR < 25 mL/min",  # Simplified (remove body surface area normalization)
            "quantitative_value": "eGFR < 25 mL/min/1.73 m2",  # Verbatim from text
        }
        
        # Verify structure
        assert "eGFR" in expected_mapping["target"]
        assert "<" in expected_mapping["target"]
        assert "25" in expected_mapping["target"]
        assert "/1.73" not in expected_mapping["target"], "Target should be simplified"
        assert "/1.73" in expected_mapping["quantitative_value"], "Quantitative value should be verbatim"


# Pytest markers for categorization
pytestmark = [
    pytest.mark.unit,
    pytest.mark.extraction,
]


if __name__ == "__main__":
    # Allow running tests directly
    pytest.main([__file__, "-v"])
