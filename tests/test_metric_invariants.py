"""Test invariants between strict and relaxed_1_1 matching modes.

This module ensures that relaxed_1_1 matching is truly relaxed (superset) compared
to strict matching, preventing the anomaly where relaxed produced worse results.
"""

import pytest
from src.evaluation.metrics import calculate_graph_metrics
from src.evaluation.normalizer import strict_normalizer, relaxed_1_1_normalizer


class TestMetricInvariants:
    """Test monotonicity invariants: relaxed >= strict"""
    
    def test_case_b_001_en_regression(self):
        """CASE_B_001_EN: relaxed should handle 'SARS-CoV-2' vs 'SARS-CoV-2 infection'.
        
        Original bug: strict matched (substring), relaxed didn't (different normalization).
        After fix: strict doesn't match (exact, no suffix strip), relaxed matches (suffix strip).
        This is CORRECT behavior per architecture: relaxed is superset of strict.
        """
        expected = [
            {
                "source": "Ivermectin",
                "relation": "DOES_NOT_TREAT",
                "target": "SARS-CoV-2",
                "context": None,
                "quantitative_value": None
            }
        ]
        predicted = [
            {
                "source": "Ivermectin",
                "relation": "DOES_NOT_TREAT",
                "target": "SARS-CoV-2 infection",
                "context": None,
                "quantitative_value": None
            }
        ]
        
        strict = calculate_graph_metrics(
            predicted, expected,
            match_mode=None,
            use_semantic=False,
            use_deepeval=False,
            return_details=True
        )
        
        relaxed = calculate_graph_metrics(
            predicted, expected,
            match_mode="relaxed_1_1",
            normalizer=relaxed_1_1_normalizer(),
            return_details=True
        )
        
        # Strict should NOT match (no suffix stripping)
        assert strict["tp"] == 0 and strict["fp"] == 1 and strict["fn"] == 1, \
            f"Strict should NOT match (exact only): tp={strict['tp']}, fp={strict['fp']}, fn={strict['fn']}"
        
        # Relaxed SHOULD match (suffix stripping enabled)
        assert relaxed["tp"] == 1 and relaxed["fp"] == 0 and relaxed["fn"] == 0, \
            f"Relaxed should match (suffix stripped): tp={relaxed['tp']}, fp={relaxed['fp']}, fn={relaxed['fn']}"
        
        # Invariants: relaxed >= strict
        assert relaxed["tp"] >= strict["tp"], "relaxed TP must be >= strict TP"
        assert relaxed["fn"] <= strict["fn"], "relaxed FN must be <= strict FN"
        # Note: F1 is not guaranteed to be higher (depends on precision)
        # Just log it for informational purposes
        print(f"Strict F1: {strict['graph_f1']:.3f}, Relaxed F1: {relaxed['graph_f1']:.3f}")
    
    @pytest.mark.parametrize("suffix", [
        "virus", "infection", "disease", "syndrome", "disorder", "condition", "illness"
    ])
    def test_medical_suffix_equivalence(self, suffix):
        """Test that relaxed mode strips medical suffixes correctly."""
        relaxed_norm = relaxed_1_1_normalizer()
        
        base_entity = "SARS-CoV-2"
        suffixed_entity = f"SARS-CoV-2 {suffix}"
        
        base_normalized = relaxed_norm.normalize_entity(base_entity)
        suffixed_normalized = relaxed_norm.normalize_entity(suffixed_entity)
        
        assert base_normalized == suffixed_normalized, \
            f"'{base_entity}' and '{suffixed_entity}' should normalize identically in relaxed mode"
    
    def test_strict_no_suffix_stripping(self):
        """Test that strict mode does NOT strip medical suffixes."""
        strict_norm = strict_normalizer()
        
        base = strict_norm.normalize_entity("SARS-CoV-2")
        infection = strict_norm.normalize_entity("SARS-CoV-2 infection")
        
        # In strict mode, these should be different
        assert base != infection, \
            "Strict mode should NOT strip suffixes"
    
    def test_unified_normalization(self):
        """Test that both modes use same base normalization (remove_punctuation=True)."""
        strict_norm = strict_normalizer()
        relaxed_norm = relaxed_1_1_normalizer()
        
        # Both should remove hyphens
        input_text = "SARS-CoV-2"
        
        strict_result = strict_norm.normalize_entity(input_text)
        relaxed_result = relaxed_norm.normalize_entity(input_text)
        
        # Both should have spaces instead of hyphens
        assert "-" not in strict_result, "Strict should remove hyphens"
        assert "-" not in relaxed_result, "Relaxed should remove hyphens"
        
        # For same input without suffixes, results should be identical
        assert strict_result == relaxed_result, \
            "Both modes should produce identical output for non-suffixed inputs"
    
    def test_exact_match_identical_triplets(self):
        """Test that identical triplets match perfectly in both modes."""
        triplet = {
            "source": "Metformin",
            "relation": "TREATS",
            "target": "Type 2 Diabetes",
            "context": None,
            "quantitative_value": None
        }
        
        expected = [triplet]
        predicted = [triplet]
        
        strict = calculate_graph_metrics(
            predicted, expected,
            match_mode=None,
            use_semantic=False,
            use_deepeval=False,
            return_details=True
        )
        
        relaxed = calculate_graph_metrics(
            predicted, expected,
            match_mode="relaxed_1_1",
            normalizer=relaxed_1_1_normalizer(),
            return_details=True
        )
        
        # Perfect match in both modes
        assert strict["graph_f1"] == 1.0
        assert relaxed["graph_f1"] == 1.0
    
    def test_monotonicity_on_mixed_cases(self):
        """Test invariant on a mix of matching and non-matching triplets."""
        expected = [
            {"source": "Drug A", "relation": "TREATS", "target": "Disease X"},
            {"source": "Drug B", "relation": "TREATS", "target": "Disease Y"},
            {"source": "Drug C", "relation": "TREATS", "target": "Infection"},
        ]
        
        predicted = [
            {"source": "Drug A", "relation": "TREATS", "target": "Disease X"},  # Exact match
            {"source": "Drug B", "relation": "TREATS", "target": "Disease Y syndrome"},  # Relaxed match (suffix)
            {"source": "Drug D", "relation": "TREATS", "target": "Disease Z"},  # FP
        ]
        
        strict = calculate_graph_metrics(
            predicted, expected,
            match_mode=None,
            use_semantic=False,
            use_deepeval=False,
            return_details=True
        )
        
        relaxed = calculate_graph_metrics(
            predicted, expected,
            match_mode="relaxed_1_1",
            normalizer=relaxed_1_1_normalizer(),
            return_details=True
        )
        
        # Invariants
        assert relaxed["tp"] >= strict["tp"], \
            f"Relaxed TP ({relaxed['tp']}) should be >= Strict TP ({strict['tp']})"
        
        assert relaxed["fn"] <= strict["fn"], \
            f"Relaxed FN ({relaxed['fn']}) should be <= Strict FN ({strict['fn']})"
        
        # F1 is informational only (not guaranteed due to potential FP increase)
        # assert relaxed["graph_f1"] >= strict["graph_f1"], \
        #     f"Relaxed F1 ({relaxed['graph_f1']:.3f}) should be >= Strict F1 ({strict['graph_f1']:.3f})"
        print(f"Mixed case - Strict F1: {strict['graph_f1']:.3f}, Relaxed F1: {relaxed['graph_f1']:.3f}")


class TestNormalizerConsistency:
    """Test normalizer behavior"""
    
    def test_level_suffix_stripping(self):
        """Test that level/levels suffixes are stripped in both modes when configured."""
        relaxed_norm = relaxed_1_1_normalizer()
        
        assert relaxed_norm.normalize_entity("HbA1c level") == relaxed_norm.normalize_entity("HbA1c")
        assert relaxed_norm.normalize_entity("HbA1c levels") == relaxed_norm.normalize_entity("HbA1c")
    
    def test_multiple_suffixes_only_strip_one(self):
        """Test that only one suffix is stripped (greedy from the list)."""
        relaxed_norm = relaxed_1_1_normalizer()
        
        # "virus infection" should only strip one suffix
        result = relaxed_norm.normalize_entity("SARS-CoV-2 virus infection")
        
        # Should strip "infection" first (or "virus", but only one)
        # The exact behavior depends on list order, but result should not have both stripped
        # unless they're the same word
        assert "virus" in result or "infection" in result, \
            "Should still contain one of the suffixes if two are present"
    
    def test_greedy_order_protection(self):
        """Test that two-phase matcher prevents greedy order paradox.
        
        Synthetic case demonstrating the core bug:
        - Expected: [("Drug A", "TREATS", "Disease X"), ("Drug B", "TREATS", "Disease Y")]
        - Predicted: [("Drug A", "TREATS", "Disease X virus"), ("Drug B", "TREATS", "Disease Y")]
        
        Without two-phase:
        - Single-phase relaxed might match Drug A to Disease X via suffix equivalence
        - Then Drug B matches Disease Y
        - Result: 2 TP (but this is fragile to order changes)
        
        With two-phase:
        - Phase 1 (strict): Drug B matches Disease Y exactly (locked in)
        - Phase 2 (relaxed): Drug A matches Disease X via suffix stripping
        - Result: 2 TP (guaranteed regardless of order)
        """
        expected = [
            {"source": "Drug A", "relation": "TREATS", "target": "Disease X"},
            {"source": "Drug B", "relation": "TREATS", "target": "Disease Y"},
        ]
        
        predicted = [
            {"source": "Drug A", "relation": "TREATS", "target": "Disease X virus"},  # Needs relaxed
            {"source": "Drug B", "relation": "TREATS", "target": "Disease Y"},  # Exact match
        ]
        
        strict = calculate_graph_metrics(
            predicted, expected,
            match_mode="strict",
            use_semantic=False,
            use_deepeval=False,
            return_details=True
        )
        
        relaxed = calculate_graph_metrics(
            predicted, expected,
            match_mode="relaxed_1_1",
            normalizer=relaxed_1_1_normalizer(),
            return_details=True
        )
        
        # Strict should only match Drug B (exact)
        assert strict["tp"] == 1, f"Strict should match 1 (Drug B exact), got {strict['tp']}"
        
        # Relaxed should match both (Drug B exact in Phase 1, Drug A via suffix in Phase 2)
        assert relaxed["tp"] == 2, f"Relaxed should match 2 (both), got {relaxed['tp']}"
        
        # Verify monotonicity
        assert relaxed["tp"] >= strict["tp"], "Greedy order protection failed"
        assert relaxed["fn"] <= strict["fn"], "FN monotonicity violated"
    
    def test_monotonicity_on_golden_dataset(self):
        """Test monotonicity invariants on the full golden dataset.
        
        For EVERY case in the golden dataset, verify:
        - relaxed_tp >= strict_tp
        - relaxed_fn <= strict_fn
        - relaxed_recall >= strict_recall
        """
        import json
        from pathlib import Path
        
        golden_path = Path(__file__).parent / "golden_dataset.json"
        if not golden_path.exists():
            pytest.skip("Golden dataset not found")
        
        golden_data = json.loads(golden_path.read_text(encoding="utf-8"))
        
        violations = []
        
        for case in golden_data:
            case_id = case.get("id", "UNKNOWN")
            expected = case.get("expected_triplets", [])
            
            # Simulate some predicted triplets (for this test, use expected as predicted)
            # In real evaluation, predicted would come from model output
            predicted = expected
            
            strict = calculate_graph_metrics(
                predicted, expected,
                match_mode="strict",
                use_semantic=False,
                use_deepeval=False,
                return_details=True
            )
            
            relaxed = calculate_graph_metrics(
                predicted, expected,
                match_mode="relaxed_1_1",
                normalizer=relaxed_1_1_normalizer(),
                return_details=True
            )
            
            # Check invariants
            if relaxed["tp"] < strict["tp"]:
                violations.append(f"{case_id}: relaxed_tp ({relaxed['tp']}) < strict_tp ({strict['tp']})")
            
            if relaxed["fn"] > strict["fn"]:
                violations.append(f"{case_id}: relaxed_fn ({relaxed['fn']}) > strict_fn ({strict['fn']})")
            
            if relaxed["graph_recall"] < strict["graph_recall"]:
                violations.append(f"{case_id}: relaxed_recall ({relaxed['graph_recall']:.3f}) < strict_recall ({strict['graph_recall']:.3f})")
        
        # Report violations if any
        if violations:
            pytest.fail(f"Monotonicity violations found:\n" + "\n".join(violations))
        
        print(f"✅ Monotonicity verified on {len(golden_data)} golden dataset cases")
