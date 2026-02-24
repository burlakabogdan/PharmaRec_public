
import pytest
from src.evaluation.normalizer import canonicalize_pathogen_target

def test_pathogen_normalization_matches():
    """Test standard pathogen cases."""
    cases = [
        ("SARS-CoV-2 infection", "SARS-CoV-2"),
        ("H. pylori infection", "H. pylori"),
        ("Candida albicans infection", "Candida albicans"),
        ("COVID-19 infection", "COVID-19"),
    ]
    for input_target, expected in cases:
        fact = {"target": input_target, "source": "Drug", "relation": "TREATS"}
        result = canonicalize_pathogen_target(fact)
        assert result["target"] == expected, f"Failed for {input_target}"

def test_generic_infection_prefix_preserved():
    """Test that generic/anatomical prefixes are NOT stripped."""
    cases = [
        "Urinary tract infection",
        "Respiratory tract infection",
        "Skin infection",
        "Bacterial infection",
        "Viral infection",
        "Fungal infection",
        "Severe infection",
        "Acute infection",
        "Secondary infection",
    ]
    for target in cases:
        fact = {"target": target, "source": "Drug", "relation": "TREATS"}
        result = canonicalize_pathogen_target(fact)
        assert result["target"] == target, f"Should not have modified {target}"

def test_no_infection_suffix_unchanged():
    """Test that targets without ' infection' suffix are unchanged."""
    cases = [
        "SARS-CoV-2",
        "Diabetes",
        "Hypertension",
        "Pain",
    ]
    for target in cases:
        fact = {"target": target, "source": "Drug", "relation": "TREATS"}
        result = canonicalize_pathogen_target(fact)
        assert result["target"] == target

def test_case_insensitivity_handling():
    """Test handling of mixed case inputs."""
    # Suffix matching is case insensitive in the implementation
    fact = {"target": "SARS-CoV-2 INFECTION", "source": "Drug"}
    # The implementation strips 10 chars, so it should preserve the prefix case
    # "SARS-CoV-2 INFECTION"[:-10] -> "SARS-CoV-2 " -> strip -> "SARS-CoV-2"
    result = canonicalize_pathogen_target(fact)
    assert result["target"] == "SARS-CoV-2"

    # Generic check is also case insensitive
    fact = {"target": "URINARY TRACT INFECTION", "source": "Drug"}
    result = canonicalize_pathogen_target(fact)
    assert result["target"] == "URINARY TRACT INFECTION"
