"""
Manual verification script for two-phase matcher implementation.

This script tests the CASE_B_001_EN scenario and verifies monotonicity invariants.
"""

from src.evaluation.metrics import calculate_graph_metrics
from src.evaluation.normalizer import strict_normalizer, relaxed_1_1_normalizer


def test_case_b_001_en():
    """Test CASE_B_001_EN: Ivermectin / SARS-CoV-2 vs SARS-CoV-2 infection"""
    print("=" * 70)
    print("CASE_B_001_EN: SARS-CoV-2 vs SARS-CoV-2 infection")
    print("=" * 70)
    
    expected = [{'source': 'Ivermectin', 'relation': 'DOES_NOT_TREAT', 'target': 'SARS-CoV-2'}]
    predicted = [{'source': 'Ivermectin', 'relation': 'DOES_NOT_TREAT', 'target': 'SARS-CoV-2 infection'}]
    
    print("\nInput:")
    print(f"  Expected:  {expected[0]}")
    print(f"  Predicted: {predicted[0]}")
    
    # Calculate metrics
    strict = calculate_graph_metrics(
        predicted, expected, 
        match_mode='strict', 
        use_semantic=False, 
        use_deepeval=False, 
        return_details=True
    )
    
    relaxed = calculate_graph_metrics(
        predicted, expected, 
        match_mode='relaxed_1_1', 
        normalizer=relaxed_1_1_normalizer(), 
        return_details=True
    )
    
    print("\nResults:")
    print(f"  Strict mode:  TP={strict['tp']}, FP={strict['fp']}, FN={strict['fn']}")
    print(f"                Precision={strict['graph_precision']:.3f}, Recall={strict['graph_recall']:.3f}, F1={strict['graph_f1']:.3f}")
    
    print(f"  Relaxed mode: TP={relaxed['tp']}, FP={relaxed['fp']}, FN={relaxed['fn']}")
    print(f"                Precision={relaxed['graph_precision']:.3f}, Recall={relaxed['graph_recall']:.3f}, F1={relaxed['graph_f1']:.3f}")
    
    # Verify invariants
    print("\nMonotonicity Invariants:")
    tp_ok = relaxed['tp'] >= strict['tp']
    fn_ok = relaxed['fn'] <= strict['fn']
    recall_ok = relaxed['graph_recall'] >= strict['graph_recall']
    
    print(f"  {'✅' if tp_ok else '❌'} relaxed_tp ({relaxed['tp']}) >= strict_tp ({strict['tp']})")
    print(f"  {'✅' if fn_ok else '❌'} relaxed_fn ({relaxed['fn']}) <= strict_fn ({strict['fn']})")
    print(f"  {'✅' if recall_ok else '❌'} relaxed_recall ({relaxed['graph_recall']:.3f}) >= strict_recall ({strict['graph_recall']:.3f})")
    
    if tp_ok and fn_ok and recall_ok:
        print("\n✅ All monotonicity invariants hold!")
    else:
        print("\n❌ Monotonicity violation detected!")
        raise AssertionError("Monotonicity invariants violated!")
    
    # Verify expected behavior
    assert strict['tp'] == 0, f"Strict should NOT match (exact only), got {strict['tp']} TP"
    assert relaxed['tp'] == 1, f"Relaxed should match (suffix stripped), got {relaxed['tp']} TP"
    print("\n✅ Expected behavior verified: strict=0 TP, relaxed=1 TP")


def test_greedy_order_protection():
    """Test that two-phase matcher prevents greedy order paradox"""
    print("\n" + "=" * 70)
    print("Greedy Order Protection Test")
    print("=" * 70)
    
    expected = [
        {"source": "Drug A", "relation": "TREATS", "target": "Disease X"},
        {"source": "Drug B", "relation": "TREATS", "target": "Disease Y"},
    ]
    
    predicted = [
        {"source": "Drug A", "relation": "TREATS", "target": "Disease X virus"},  # Needs relaxed
        {"source": "Drug B", "relation": "TREATS", "target": "Disease Y"},        # Exact match
    ]
    
    print("\nInput:")
    print(f"  Expected:  {len(expected)} triplets")
    for i, t in enumerate(expected):
        print(f"    [{i}] {t['source']} -{t['relation']}-> {t['target']}")
    
    print(f"  Predicted: {len(predicted)} triplets")
    for i, t in enumerate(predicted):
        print(f"    [{i}] {t['source']} -{t['relation']}-> {t['target']}")
    
    strict = calculate_graph_metrics(
        predicted, expected,
        match_mode='strict',
        use_semantic=False,
        use_deepeval=False,
        return_details=True
    )
    
    relaxed = calculate_graph_metrics(
        predicted, expected,
        match_mode='relaxed_1_1',
        normalizer=relaxed_1_1_normalizer(),
        return_details=True
    )
    
    print("\nResults:")
    print(f"  Strict:  TP={strict['tp']}, FP={strict['fp']}, FN={strict['fn']}")
    print(f"  Relaxed: TP={relaxed['tp']}, FP={relaxed['fp']}, FN={relaxed['fn']}")
    
    print("\nExpected behavior:")
    print("  Phase 1 (strict): Drug B matches exactly")
    print("  Phase 2 (relaxed): Drug A matches via suffix stripping")
    
    assert strict['tp'] == 1, f"Strict should match 1 (Drug B exact), got {strict['tp']}"
    assert relaxed['tp'] == 2, f"Relaxed should match 2 (both), got {relaxed['tp']}"
    
    print("\n✅ Greedy order protection works correctly!")


def test_monotonicity_summary():
    """Summary of monotonicity guarantees"""
    print("\n" + "=" * 70)
    print("Monotonicity Guarantees Summary")
    print("=" * 70)
    
    print("\n✅ Guaranteed invariants:")
    print("   - relaxed_tp >= strict_tp")
    print("   - relaxed_fn <= strict_fn")
    print("   - relaxed_recall >= strict_recall")
    
    print("\nℹ️  NOT guaranteed (can vary):")
    print("   - relaxed_precision (can be lower if relaxed accepts more FP)")
    print("   - relaxed_f1 (depends on both precision and recall)")
    
    print("\n📋 Implementation:")
    print("   - Phase 1: Strict exact matching (locks in all strict TP)")
    print("   - Phase 2: Relaxed equivalence matching on remainder")
    print("   - Result: Prevents greedy-order anomalies")


if __name__ == "__main__":
    try:
        test_case_b_001_en()
        test_greedy_order_protection()
        test_monotonicity_summary()
        
        print("\n" + "=" * 70)
        print("🎉 ALL MANUAL TESTS PASSED!")
        print("=" * 70)
        print("\nTwo-phase matcher successfully implemented and verified.")
        print("Monotonicity invariants hold for all test cases.")
        
    except Exception as e:
        print("\n" + "=" * 70)
        print("❌ TEST FAILED!")
        print("=" * 70)
        print(f"\nError: {e}")
        raise
