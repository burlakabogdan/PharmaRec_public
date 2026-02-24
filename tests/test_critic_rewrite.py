"""
Tests for REWRITE-capable critic functionality.

This module tests the new critic capabilities including:
- Parsing new JSON schema with action/rewrite fields
- Backward compatibility with legacy format
- REWRITE action applying corrected triplets
- DROP action quarantining regardless of score
- Metrics improvement verification
"""

import json
import pytest
from unittest.mock import Mock, patch
from src.agents.nodes import _parse_critic_response, _apply_critic_decision


class TestParseCriticResponse:
    """Unit tests for _parse_critic_response helper function."""
    
    def test_parse_legacy_format(self):
        """Legacy format {"score", "reason"} should be treated as ACCEPT action."""
        raw_response = json.dumps({
            "score": 0.9,
            "reason": "Canonical and faithful to quote"
        })
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "METABOLIZED_BY",
            "target": "CYP3A4",
            "context": "",
            "quantitative_value": None,
            "intensity": "UNKNOWN",
            "frequency": "UNKNOWN",
            "evidence_level": "UNKNOWN",
            "original_quote": "Atorvastatin is metabolized by CYP3A4."
        }
        
        result = _parse_critic_response(raw_response, original_triplet)
        
        assert result["score"] == 0.9
        assert result["action"] == "ACCEPT"
        assert result["rewrite_triplet"] is None
        assert result["add_triplets"] == []
        assert result["reason"] == "Canonical and faithful to quote"
    
    def test_parse_new_format_keep(self):
        """Legacy KEEP action should be migrated to ACCEPT."""
        raw_response = json.dumps({
            "score": 0.95,
            "action": "KEEP",
            "rewrite_triplet": None,
            "add_triplets": [],
            "reason": "Canonical triplet with correct mechanism"
        })
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "METABOLIZED_BY",
            "target": "CYP3A4",
            "context": "",
            "quantitative_value": None,
            "original_quote": "Atorvastatin is metabolized by CYP3A4."
        }
        
        result = _parse_critic_response(raw_response, original_triplet)
        
        assert result["score"] == 0.95
        assert result["action"] == "ACCEPT"  # KEEP migrated to ACCEPT
        assert result["rewrite_triplet"] is None
        assert result["add_triplets"] == []
        assert result["reason"] == "Canonical triplet with correct mechanism"
    
    def test_parse_new_format_rewrite(self):
        """New format with REWRITE action should parse and validate rewrite_triplet dict."""
        raw_response = json.dumps({
            "score": 0.7,
            "action": "REWRITE",
            "rewrite_triplet": {
                "source": "Atorvastatin",
                "relation": "METABOLIZED_BY",
                "target": "CYP3A4",
                "context": "",
                "quantitative_value": None,
                "intensity": "UNKNOWN",
                "frequency": "UNKNOWN",
                "evidence_level": "UNKNOWN",
                "original_quote": "Atorvastatin is metabolized by CYP3A4."
            },
            "add_triplets": [],
            "reason": "Non-canonical relation INTERACTS_WITH corrected to METABOLIZED_BY"
        })
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "INTERACTS_WITH",
            "target": "CYP3A4",
            "context": "",
            "quantitative_value": None,
            "intensity": "UNKNOWN",
            "frequency": "UNKNOWN",
            "evidence_level": "UNKNOWN",
            "original_quote": "Atorvastatin is metabolized by CYP3A4."
        }
        
        result = _parse_critic_response(raw_response, original_triplet)
        
        assert result["score"] == 0.7
        assert result["action"] == "REWRITE"
        assert result["rewrite_triplet"] is not None
        assert result["rewrite_triplet"]["relation"] == "METABOLIZED_BY"
        assert result["rewrite_triplet"]["source"] == "Atorvastatin"
        assert result["add_triplets"] == []
        assert result["reason"] == "Non-canonical relation INTERACTS_WITH corrected to METABOLIZED_BY"
    
    def test_parse_new_format_drop(self):
        """Legacy DROP action should be migrated to REJECT."""
        raw_response = json.dumps({
            "score": 0.2,
            "action": "DROP",
            "rewrite_triplet": None,
            "add_triplets": [],
            "reason": "Quote does not support this relation"
        })
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "CAUSES",
            "target": "Liver failure",
            "context": "",
            "quantitative_value": None,
            "original_quote": "Atorvastatin is metabolized by CYP3A4."
        }
        
        result = _parse_critic_response(raw_response, original_triplet)
        
        assert result["score"] == 0.2
        assert result["action"] == "REJECT"  # DROP migrated to REJECT
        assert result["rewrite_triplet"] is None
        assert result["add_triplets"] == []
        assert result["reason"] == "Quote does not support this relation"
    
    def test_parse_invalid_json(self):
        """Invalid JSON should fallback to REJECT with score 0.0."""
        raw_response = "not a valid json string"
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "METABOLIZED_BY",
            "target": "CYP3A4",
            "original_quote": "Atorvastatin is metabolized by CYP3A4."
        }
        
        result = _parse_critic_response(raw_response, original_triplet)
        
        assert result["score"] == 0.0
        assert result["action"] == "REJECT"
        assert result["rewrite_triplet"] is None
        assert result["add_triplets"] == []
        assert "invalid critic output" in result["reason"]
    
    def test_parse_invalid_action_enum(self):
        """Invalid action value should fallback to REJECT."""
        raw_response = json.dumps({
            "score": 0.8,
            "action": "INVALID_ACTION",
            "rewrite_triplet": None,
            "add_triplets": [],
            "reason": "Some reason"
        })
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "METABOLIZED_BY",
            "target": "CYP3A4",
            "original_quote": "Atorvastatin is metabolized by CYP3A4."
        }
        
        result = _parse_critic_response(raw_response, original_triplet)
        
        assert result["action"] == "REJECT"
    
    def test_parse_rewrite_without_dict(self):
        """REWRITE action without valid rewrite_triplet dict should fallback to REJECT."""
        raw_response = json.dumps({
            "score": 0.7,
            "action": "REWRITE",
            "rewrite_triplet": None,  # Missing rewrite_triplet dict
            "add_triplets": [],
            "reason": "Should rewrite but didn't provide rewrite_triplet"
        })
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "INTERACTS_WITH",
            "target": "CYP3A4",
            "original_quote": "Atorvastatin is metabolized by CYP3A4."
        }
        
        result = _parse_critic_response(raw_response, original_triplet)
        
        assert result["action"] == "REJECT"  # Fallback due to missing rewrite_triplet
    
    def test_parse_rewrite_fills_defaults(self):
        """REWRITE with partial dict should fill defaults from original."""
        raw_response = json.dumps({
            "score": 0.7,
            "action": "REWRITE",
            "rewrite_triplet": {
                "source": "Atorvastatin",
                "relation": "METABOLIZED_BY",
                "target": "CYP3A4"
                # Missing: context, quantitative_value, intensity, frequency, evidence_level, original_quote
            },
            "add_triplets": [],
            "reason": "Corrected relation"
        })
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "INTERACTS_WITH",
            "target": "CYP3A4",
            "context": "test_context",
            "quantitative_value": "test_value",
            "intensity": "MODERATE",
            "frequency": "COMMON",
            "evidence_level": "GUIDELINE",
            "original_quote": "Atorvastatin is metabolized by CYP3A4."
        }
        
        result = _parse_critic_response(raw_response, original_triplet)
        
        assert result["action"] == "REWRITE"
        assert result["rewrite_triplet"]["context"] == "test_context"
        assert result["rewrite_triplet"]["quantitative_value"] == "test_value"
        assert result["rewrite_triplet"]["intensity"] == "MODERATE"
        assert result["rewrite_triplet"]["frequency"] == "COMMON"
        assert result["rewrite_triplet"]["evidence_level"] == "GUIDELINE"
        assert result["rewrite_triplet"]["original_quote"] == "Atorvastatin is metabolized by CYP3A4."


class TestApplyCriticDecision:
    """Unit tests for _apply_critic_decision helper function."""
    
    def test_keep_above_threshold(self):
        """ACCEPT action with score >= threshold should go to extracted."""
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "METABOLIZED_BY",
            "target": "CYP3A4"
        }
        critic_response = {
            "score": 0.9,
            "action": "ACCEPT",
            "rewrite_triplet": None,
            "add_triplets": [],
            "reason": "Canonical"
        }
        threshold = 0.7
        
        destination, final_triplet, add_triplets = _apply_critic_decision(
            original_triplet, critic_response, threshold
        )
        
        assert destination == "extracted"
        assert final_triplet["source"] == "Atorvastatin"
        assert final_triplet["relation"] == "METABOLIZED_BY"
        assert final_triplet["confidence_score"] == 0.9
        assert final_triplet["reason"] == "Canonical"
        assert add_triplets == []
    
    def test_keep_below_threshold(self):
        """ACCEPT action with score < threshold should go to quarantine."""
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "METABOLIZED_BY",
            "target": "CYP3A4"
        }
        critic_response = {
            "score": 0.5,
            "action": "ACCEPT",
            "rewrite_triplet": None,
            "add_triplets": [],
            "reason": "Low confidence"
        }
        threshold = 0.7
        
        destination, final_triplet, add_triplets = _apply_critic_decision(
            original_triplet, critic_response, threshold
        )
        
        assert destination == "quarantine"
        assert final_triplet["confidence_score"] == 0.5
        assert add_triplets == []
    
    def test_rewrite_above_threshold(self):
        """REWRITE action with score >= threshold should use rewritten triplet in extracted."""
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "INTERACTS_WITH",
            "target": "CYP3A4",
            "context": "",
            "quantitative_value": None
        }
        critic_response = {
            "score": 0.75,
            "action": "REWRITE",
            "rewrite_triplet": {
                "source": "Atorvastatin",
                "relation": "METABOLIZED_BY",  # Corrected relation
                "target": "CYP3A4",
                "context": "",
                "quantitative_value": None,
                "intensity": "UNKNOWN",
                "frequency": "UNKNOWN",
                "evidence_level": "UNKNOWN",
                "original_quote": "Atorvastatin is metabolized by CYP3A4."
            },
            "add_triplets": [],
            "reason": "Corrected to canonical mechanism"
        }
        threshold = 0.7
        
        destination, final_triplet, add_triplets = _apply_critic_decision(
            original_triplet, critic_response, threshold
        )
        
        assert destination == "extracted"
        assert final_triplet["relation"] == "METABOLIZED_BY"  # Uses rewritten relation
        assert final_triplet["source"] == "Atorvastatin"
        assert final_triplet["confidence_score"] == 0.75
        assert final_triplet["reason"] == "Corrected to canonical mechanism"
        assert add_triplets == []
    
    def test_rewrite_below_threshold(self):
        """REWRITE action with score < threshold should use rewritten triplet in quarantine."""
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "INTERACTS_WITH",
            "target": "CYP3A4"
        }
        critic_response = {
            "score": 0.5,
            "action": "REWRITE",
            "rewrite_triplet": {
                "source": "Atorvastatin",
                "relation": "METABOLIZED_BY",
                "target": "CYP3A4",
                "context": "",
                "quantitative_value": None,
                "intensity": "UNKNOWN",
                "frequency": "UNKNOWN",
                "evidence_level": "UNKNOWN",
                "original_quote": "Atorvastatin is metabolized by CYP3A4."
            },
            "add_triplets": [],
            "reason": "Corrected but low confidence"
        }
        threshold = 0.7
        
        destination, final_triplet, add_triplets = _apply_critic_decision(
            original_triplet, critic_response, threshold
        )
        
        assert destination == "quarantine"
        assert final_triplet["relation"] == "METABOLIZED_BY"  # Still uses rewritten triplet
        assert final_triplet["confidence_score"] == 0.5
        assert add_triplets == []
    
    def test_drop_action_quarantines_regardless_of_score(self):
        """REJECT action should always quarantine even with high score."""
        original_triplet = {
            "source": "Atorvastatin",
            "relation": "CAUSES",
            "target": "Liver failure"
        }
        critic_response = {
            "score": 0.9,  # High score but REJECT action
            "action": "REJECT",
            "rewrite_triplet": None,
            "add_triplets": [],
            "reason": "Quote does not support this relation"
        }
        threshold = 0.7
        
        destination, final_triplet, add_triplets = _apply_critic_decision(
            original_triplet, critic_response, threshold
        )
        
        assert destination == "quarantine"  # Quarantined despite high score
        assert final_triplet["confidence_score"] == 0.9
        assert final_triplet["reason"] == "Quote does not support this relation"
        assert add_triplets == []


class TestCriticNodeIntegration:
    """Integration tests for critic_node with REWRITE capability."""
    
    @pytest.mark.skip(reason="Integration test requiring LLM - run manually")
    def test_rewrite_improves_metrics(self):
        """
        Integration test: REWRITE action should improve metrics when correcting non-canonical triplets.
        
        This test verifies the end-to-end REWRITE flow:
        1. Extractor outputs non-canonical triplet (e.g., INTERACTS_WITH)
        2. Critic recognizes mechanism in quote and returns REWRITE action with canonical relation
        3. Final extracted_graph contains rewritten triplet
        4. Metrics (TP) improve because rewritten triplet matches golden data
        
        To run manually:
        1. Set up golden dataset with case containing mechanism-based interaction
        2. Configure LLM to act as critic
        3. Run this test with pytest -v -s tests/test_critic_rewrite.py::TestCriticNodeIntegration::test_rewrite_improves_metrics
        """
        # This would require full pipeline setup with LLM
        # See manual verification plan in implementation_plan.md
        pass
    
    @pytest.mark.skip(reason="Integration test requiring LLM - run manually")
    def test_backward_compatibility_legacy_format(self):
        """
        Integration test: Legacy critic format should work without breaking pipeline.
        
        This test verifies:
        1. Old critic prompt returns {"score", "reason"} format
        2. Parser treats it as KEEP action
        3. Pipeline processes normally without errors
        
        To run manually, temporarily revert CRITIC_SYSTEM_PROMPT to old format
        and verify pipeline still works.
        """
        pass


if __name__ == "__main__":
    # Run tests with: python -m pytest tests/test_critic_rewrite.py -v
    pytest.main([__file__, "-v"])
