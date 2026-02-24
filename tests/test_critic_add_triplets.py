"""
Tests for add_triplets capability in critic component.

This module tests the new add_triplets capability including:
- Parsing add_triplets field from critic response
- Validating and filling defaults for add_triplets
- Backward compatibility with legacy DERIVE action
- Multi-hop reasoning support
"""

import json
import pytest
from src.agents.nodes import _parse_critic_response, _apply_critic_decision


def test_parse_add_triplets():
    """Test parsing add_triplets field from critic response."""
    raw_response = '''{
        "score": 0.80,
        "action": "ACCEPT",
        "rewrite_triplet": null,
        "add_triplets": [
            {
                "source": "Ketoconazole",
                "relation": "INCREASES",
                "target": "Simvastatin Plasma Concentration",
                "context": "via CYP3A4 inhibition"
            }
        ],
        "reason": "Multi-hop inference from inhibitor + substrate"
    }'''
    
    original = {
        "source": "Ketoconazole",
        "relation": "INHIBITS",
        "target": "CYP3A4",
        "original_quote": "strong CYP3A4 inhibitors, such as Ketoconazole",
        "intensity": "STRONG",
        "frequency": "UNKNOWN",
        "evidence_level": "HIGH"
    }
    
    result = _parse_critic_response(raw_response, original)
    
    assert result["action"] == "ACCEPT"
    assert result["score"] == 0.80
    assert result["rewrite_triplet"] is None
    assert result["add_triplets"] is not None
    assert len(result["add_triplets"]) == 1
    assert result["add_triplets"][0]["source"] == "Ketoconazole"
    assert result["add_triplets"][0]["relation"] == "INCREASES"
    assert result["add_triplets"][0]["target"] == "Simvastatin Plasma Concentration"
    assert result["add_triplets"][0]["context"] == "via CYP3A4 inhibition"
    # Check defaults filled
    assert result["add_triplets"][0]["quantitative_value"] is None
    assert result["add_triplets"][0]["intensity"] == "UNKNOWN"
    assert result["add_triplets"][0]["frequency"] == "UNKNOWN"
    assert result["add_triplets"][0]["evidence_level"] == "UNKNOWN"
    assert result["add_triplets"][0]["original_quote"] == original["original_quote"]


def test_parse_legacy_derive_action():
    """Test backward compatibility: legacy DERIVE action migrated to ACCEPT with add_triplets."""
    raw_response = '''{
        "score": 0.75,
        "action": "DERIVE",
        "rewrite": null,
        "derived": [
            {
                "source": "DrugA",
                "relation": "INCREASES",
                "target": "DrugB Plasma Concentration",
                "context": "via enzyme inhibition"
            }
        ],
        "reason": "Legacy DERIVE format"
    }'''
    
    original = {
        "source": "Test",
        "relation": "INHIBITS",
        "target": "CYP3A4",
        "original_quote": "test quote"
    }
    
    result = _parse_critic_response(raw_response, original)
    
    # DERIVE should be migrated to ACCEPT
    assert result["action"] == "ACCEPT"
    # derived should be migrated to add_triplets
    assert result["add_triplets"] is not None
    assert len(result["add_triplets"]) == 1
    assert result["add_triplets"][0]["source"] == "DrugA"


def test_apply_accept_with_add_triplets():
    """Test applying ACCEPT action with add_triplets when score >= threshold."""
    original_triplet = {
        "source": "Simvastatin",
        "relation": "METABOLIZED_BY",
        "target": "CYP3A4",
        "original_quote": "Simvastatin is metabolized by CYP3A4"
    }
    
    critic_response = {
        "score": 0.85,
        "action": "ACCEPT",
        "rewrite_triplet": None,
        "add_triplets": [
            {
                "source": "Ketoconazole",
                "relation": "INCREASES",
                "target": "Simvastatin Plasma Concentration",
                "context": "via CYP3A4 inhibition",
                "quantitative_value": None
            }
        ],
        "reason": "Multi-hop inference"
    }
    
    destination, final_triplet, add_triplets = _apply_critic_decision(
        original_triplet, critic_response, threshold=0.7
    )
    
    assert destination == "extracted"
    assert final_triplet["source"] == "Simvastatin"
    assert final_triplet["confidence_score"] == 0.85
    assert len(add_triplets) == 1
    assert add_triplets[0]["source"] == "Ketoconazole"
    assert add_triplets[0]["relation"] == "INCREASES"


def test_apply_reject_with_add_triplets():
    """Test REJECT action with add_triplets: original quarantined, add_triplets still returned."""
    original_triplet = {
        "source": "Simvastatin",
        "relation": "METABOLIZED_BY",
        "target": "CYP3A4",
        "original_quote": "Simvastatin is metabolized by CYP3A4"
    }
    
    critic_response = {
        "score": 0.20,  # Low score
        "action": "REJECT",
        "rewrite_triplet": None,
        "add_triplets": [
            {
                "source": "Ketoconazole",
                "relation": "INCREASES",
                "target": "Simvastatin Plasma Concentration",
                "context": "via CYP3A4 inhibition"
            }
        ],
        "reason": "Original triplet rejected but multi-hop fact still valid"
    }
    
    destination, final_triplet, add_triplets = _apply_critic_decision(
        original_triplet, critic_response, threshold=0.7
    )
    
    # Original triplet goes to quarantine (REJECT is terminal)
    assert destination == "quarantine"
    assert final_triplet["confidence_score"] == 0.20
    # But add_triplets still returned
    assert len(add_triplets) == 1
    assert add_triplets[0]["source"] == "Ketoconazole"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
