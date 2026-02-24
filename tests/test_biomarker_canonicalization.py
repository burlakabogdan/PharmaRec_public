"""
Tests for biomarker canonicalization in extraction and critic components.

This module tests that biomarkers (HbA1c, INR, etc.) are NOT incorrectly 
canonicalized to "Plasma Concentration" form, which should only be used 
for drug exposure targets (drug substrates).
"""

import pytest
from src.core.biomarker_utils import is_biomarker_target, normalize_biomarker_target
from src.agents.nodes import _parse_critic_response, _apply_critic_decision


class TestBiomarkerDetection:
    """Test biomarker detection utility functions."""
    
    def test_is_biomarker_hba1c(self):
        """Test HbA1c detection in various forms."""
        assert is_biomarker_target("HbA1c") is True
        assert is_biomarker_target("hba1c") is True
        assert is_biomarker_target("HbA1c levels") is True
        assert is_biomarker_target("HbA1c Plasma Concentration") is True
        assert is_biomarker_target("A1c") is True
        assert is_biomarker_target("Hemoglobin A1c") is True
    
    def test_is_biomarker_inr(self):
        """Test INR detection."""
        assert is_biomarker_target("INR") is True
        assert is_biomarker_target("inr") is True
        assert is_biomarker_target("INR levels") is True
        assert is_biomarker_target("International Normalized Ratio") is True
    
    def test_is_biomarker_cholesterol(self):
        """Test cholesterol biomarker detection."""
        assert is_biomarker_target("LDL Cholesterol") is True
        assert is_biomarker_target("HDL Cholesterol") is True
        assert is_biomarker_target("Total Cholesterol") is True
        assert is_biomarker_target("cholesterol") is True
        assert is_biomarker_target("LDL") is True
    
    def test_is_biomarker_renal(self):
        """Test renal biomarker detection."""
        assert is_biomarker_target("Creatinine") is True
        assert is_biomarker_target("eGFR") is True
        assert is_biomarker_target("Creatinine Clearance") is True
        assert is_biomarker_target("creatinine levels") is True
    
    def test_is_biomarker_negative_cases(self):
        """Test that drug names are NOT detected as biomarkers."""
        assert is_biomarker_target("Simvastatin") is False
        assert is_biomarker_target("Metformin") is False
        assert is_biomarker_target("Ketoconazole") is False
        assert is_biomarker_target("Warfarin") is False
        assert is_biomarker_target("CYP3A4") is False
    
    def test_normalize_biomarker_hba1c(self):
        """Test HbA1c normalization."""
        assert normalize_biomarker_target("HbA1c levels") == "HbA1c"
        assert normalize_biomarker_target("HbA1c Plasma Concentration") == "HbA1c"
        assert normalize_biomarker_target("HbA1c") == "HbA1c"
        assert normalize_biomarker_target("HbA1c concentration") == "HbA1c"
    
    def test_normalize_biomarker_inr(self):
        """Test INR normalization."""
        assert normalize_biomarker_target("INR levels") == "INR"
        assert normalize_biomarker_target("INR") == "INR"
        assert normalize_biomarker_target("INR level") == "INR"
    
    def test_normalize_preserves_case(self):
        """Test that normalization preserves original case."""
        assert normalize_biomarker_target("LDL Cholesterol levels") == "LDL Cholesterol"
        assert normalize_biomarker_target("Blood Glucose concentration") == "Blood Glucose"


class TestCriticBiomarkerRewrite:
    """Test critic REWRITE action for biomarker + Plasma Concentration cases."""
    
    def test_critic_rewrite_hba1c_plasma_concentration(self):
        """Test that critic rewrites HbA1c Plasma Concentration to HbA1c."""
        raw_response = '''{
            "score": 0.75,
            "action": "REWRITE",
            "rewrite_triplet": {
                "source": "Metformin",
                "relation": "DECREASES",
                "target": "HbA1c",
                "context": "",
                "quantitative_value": null
            },
            "add_triplets": [],
            "reason": "Biomarker target should not use Plasma Concentration form"
        }'''
        
        original = {
            "source": "Metformin",
            "relation": "DECREASES",
            "target": "HbA1c Plasma Concentration",
            "original_quote": "has been shown to significantly reduce HbA1c levels.",
            "context": "",
            "quantitative_value": None,
            "intensity": "UNKNOWN",
            "frequency": "UNKNOWN",
            "evidence_level": "UNKNOWN"
        }
        
        result = _parse_critic_response(raw_response, original)
        
        assert result["action"] == "REWRITE"
        assert result["rewrite_triplet"] is not None
        assert result["rewrite_triplet"]["target"] == "HbA1c"
        assert result["rewrite_triplet"]["source"] == "Metformin"
        assert result["rewrite_triplet"]["relation"] == "DECREASES"
    
    def test_critic_accept_drug_plasma_concentration(self):
        """Test that critic accepts Simvastatin Plasma Concentration (drug, not biomarker)."""
        raw_response = '''{
            "score": 0.90,
            "action": "ACCEPT",
            "rewrite_triplet": null,
            "add_triplets": [],
            "reason": "Simvastatin is a drug substrate, Plasma Concentration form is correct"
        }'''
        
        original = {
            "source": "Ketoconazole",
            "relation": "INCREASES",
            "target": "Simvastatin Plasma Concentration",
            "original_quote": "significantly increases plasma concentrations of HMG-CoA reductase activity.",
            "context": "via CYP3A4 inhibition",
            "quantitative_value": None
        }
        
        result = _parse_critic_response(raw_response, original)
        
        assert result["action"] == "ACCEPT"
        assert result["rewrite_triplet"] is None
    
    def test_apply_rewrite_hba1c(self):
        """Test applying REWRITE action for HbA1c biomarker."""
        original_triplet = {
            "source": "Metformin",
            "relation": "DECREASES",
            "target": "HbA1c Plasma Concentration",
            "original_quote": "has been shown to significantly reduce HbA1c levels."
        }
        
        critic_response = {
            "score": 0.80,
            "action": "REWRITE",
            "rewrite_triplet": {
                "source": "Metformin",
                "relation": "DECREASES",
                "target": "HbA1c",
                "context": "",
                "quantitative_value": None,
                "intensity": "UNKNOWN",
                "frequency": "UNKNOWN",
                "evidence_level": "UNKNOWN",
                "original_quote": "has been shown to significantly reduce HbA1c levels."
            },
            "add_triplets": [],
            "reason": "Biomarker target should not use Plasma Concentration form"
        }
        
        destination, final_triplet, add_triplets = _apply_critic_decision(
            original_triplet, critic_response, threshold=0.7
        )
        
        # REWRITE with score >= threshold should go to extracted
        assert destination == "extracted"
        assert final_triplet["target"] == "HbA1c"
        assert final_triplet["source"] == "Metformin"
        assert final_triplet["relation"] == "DECREASES"
        assert final_triplet["confidence_score"] == 0.80


class TestCASE_A_001_EN_Regression:
    """Test the specific CASE_A_001_EN regression case."""
    
    def test_metformin_decreases_hba1c_not_plasma_concentration(self):
        """
        CASE_A_001_EN regression test.
        
        Quote: "has been shown to significantly reduce HbA1c levels."
        Expected: Metformin DECREASES HbA1c
        Must NOT produce: Metformin DECREASES HbA1c Plasma Concentration
        """
        # Simulate critic response that rewrites to correct form
        raw_response = '''{
            "score": 0.85,
            "action": "REWRITE",
            "rewrite_triplet": {
                "source": "Metformin",
                "relation": "DECREASES",
                "target": "HbA1c",
                "context": "",
                "quantitative_value": null,
                "intensity": "UNKNOWN",
                "frequency": "UNKNOWN",
                "evidence_level": "UNKNOWN",
                "original_quote": "has been shown to significantly reduce HbA1c levels."
            },
            "add_triplets": [],
            "reason": "Target is biomarker HbA1c, should not use Plasma Concentration form. Rewrote from HbA1c levels/Plasma Concentration to canonical HbA1c."
        }'''
        
        original = {
            "source": "Metformin",
            "relation": "DECREASES",
            "target": "HbA1c Plasma Concentration",
            "original_quote": "has been shown to significantly reduce HbA1c levels.",
            "context": "",
            "quantitative_value": None,
            "intensity": "UNKNOWN",
            "frequency": "UNKNOWN",
            "evidence_level": "UNKNOWN"
        }
        
        result = _parse_critic_response(raw_response, original)
        destination, final_triplet, _ = _apply_critic_decision(
            original, result, threshold=0.7
        )
        
        # Verify correct canonicalization
        assert destination == "extracted"
        assert final_triplet["target"] == "HbA1c"
        assert final_triplet["target"] != "HbA1c Plasma Concentration"
        assert final_triplet["target"] != "HbA1c levels"
        assert final_triplet["source"] == "Metformin"
        assert final_triplet["relation"] == "DECREASES"


class TestOtherBiomarkers:
    """Test other common biomarkers from the dataset."""
    
    def test_warfarin_monitors_inr(self):
        """Test that INR monitoring doesn't get Plasma Concentration suffix."""
        # CASE_E_002_EN: Warfarin requires monitoring INR
        assert is_biomarker_target("INR") is True
        assert normalize_biomarker_target("INR levels") == "INR"
        assert normalize_biomarker_target("INR") == "INR"
    
    def test_ldl_cholesterol(self):
        """Test LDL Cholesterol from CASE_A_002_UA."""
        assert is_biomarker_target("LDL Cholesterol") is True
        assert normalize_biomarker_target("LDL Cholesterol levels") == "LDL Cholesterol"
        assert normalize_biomarker_target("LDL Cholesterol concentration") == "LDL Cholesterol"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
