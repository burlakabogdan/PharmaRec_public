#!/usr/bin/env python3
"""
Diagnostic script to reproduce and analyze the relaxed_1_1 vs strict metric anomaly.

Usage:
    python scripts/diagnose_metric_anomaly.py
"""

import json
from pathlib import Path
from typing import Dict, Any

from src.evaluation.metrics import calculate_graph_metrics
from src.evaluation.normalizer import strict_normalizer, relaxed_1_1_normalizer
from src.evaluation.taxonomy import classify_errors


def diagnose_case(case_id: str = "CASE_B_001_EN"):
    """
    Reproduce the metric anomaly for a specific test case.
    
    Args:
        case_id: Test case ID to diagnose
    """
    # Load dataset
    dataset_path = Path(__file__).parent.parent / "data" / "8_extraction_dataset.json"
    with dataset_path.open("r", encoding="utf-8") as f:
        dataset = json.load(f)
    
    # Find test case
    test_case = next((c for c in dataset if c["id"] == case_id), None)
    if not test_case:
        print(f"❌ Test case {case_id} not found!")
        return
    
    print(f"📋 Test Case: {case_id}")
    print(f"Category: {test_case['category']}")
    print(f"Input: {test_case['input_text'][:100]}...")
    print()
    
    # Expected triplets
    expected = test_case["expected_triplets"]
    print(f"✅ Expected triplets ({len(expected)}):")
    for t in expected:
        print(f"   {t}")
    print()
    
    # For this diagnostic, we'll simulate the predicted from the user's report
    # In real scenario, load from results/agentic/CASE_B_001_EN/agentic_graph.json
    predicted = [
        {
            "source": "Ivermectin",
            "relation": "DOES_NOT_TREAT",
            "target": "SARS-CoV-2 infection",  # Note: "infection" suffix
            "context": None,
            "quantitative_value": None
        }
    ]
    
    print(f"🔮 Predicted triplets ({len(predicted)}):")
    for t in predicted:
        print(f"   {t}")
    print()
    
    # === STRICT MODE ===
    print("=" * 80)
    print("STRICT MODE ANALYSIS")
    print("=" * 80)
    
    strict_norm = strict_normalizer()
    strict_metrics = calculate_graph_metrics(
        predicted,
        expected,
        match_mode=None,  # This triggers strict/simple mode
        use_semantic=False,
        use_deepeval=False,
        return_details=True
    )
    
    print(f"\nStrict Metrics:")
    print(f"  TP={strict_metrics['tp']}, FP={strict_metrics['fp']}, FN={strict_metrics['fn']}")
    print(f"  Precision={strict_metrics['graph_precision']:.3f}")
    print(f"  Recall={strict_metrics['graph_recall']:.3f}")
    print(f"  F1={strict_metrics['graph_f1']:.3f}")
    print(f"  Match mode: {strict_metrics['match_mode']}")
    
    print(f"\nStrict TP triplets ({len(strict_metrics['tp_triplets'])}):")
    for t in strict_metrics['tp_triplets']:
        print(f"   {t}")
    
    print(f"\nStrict FP triplets ({len(strict_metrics['fp_triplets'])}):")
    for t in strict_metrics['fp_triplets']:
        print(f"   {t}")
    
    print(f"\nStrict FN triplets ({len(strict_metrics['fn_triplets'])}):")
    for t in strict_metrics['fn_triplets']:
        print(f"   {t}")
    
    # === RELAXED_1_1 MODE ===
    print("\n" + "=" * 80)
    print("RELAXED_1_1 MODE ANALYSIS")
    print("=" * 80)
    
    relaxed_norm = relaxed_1_1_normalizer()
    relaxed_metrics = calculate_graph_metrics(
        predicted,
        expected,
        match_mode="relaxed_1_1",
        normalizer=relaxed_norm,
        return_details=True
    )
    
    print(f"\nRelaxed Metrics:")
    print(f"  TP={relaxed_metrics['tp']}, FP={relaxed_metrics['fp']}, FN={relaxed_metrics['fn']}")
    print(f"  Precision={relaxed_metrics['graph_precision']:.3f}")
    print(f"  Recall={relaxed_metrics['graph_recall']:.3f}")
    print(f"  F1={relaxed_metrics['graph_f1']:.3f}")
    print(f"  Match mode: {relaxed_metrics['match_mode']}")
    
    print(f"\nRelaxed TP triplets ({len(relaxed_metrics['tp_triplets'])}):")
    for t in relaxed_metrics['tp_triplets']:
        print(f"   {t}")
    
    print(f"\nRelaxed FP triplets ({len(relaxed_metrics['fp_triplets'])}):")
    for t in relaxed_metrics['fp_triplets']:
        print(f"   {t}")
    
    print(f"\nRelaxed FN triplets ({len(relaxed_metrics['fn_triplets'])}):")
    for t in relaxed_metrics['fn_triplets']:
        print(f"   {t}")
    
    # === NORMALIZATION DEBUG ===
    print("\n" + "=" * 80)
    print("NORMALIZATION COMPARISON")
    print("=" * 80)
    
    print("\n🔍 Strict Normalizer:")
    print(f"  Config: {strict_norm.config}")
    strict_pred_norm = [strict_norm.normalize_triplet(t) for t in predicted]
    strict_exp_norm = [strict_norm.normalize_triplet(t) for t in expected]
    
    print(f"\n  Predicted normalized:")
    for i, t in enumerate(strict_pred_norm):
        print(f"    [{i}] source_norm='{t['source_norm']}', relation_norm='{t['relation_norm']}', target_norm='{t['target_norm']}'")
    
    print(f"\n  Expected normalized:")
    for i, t in enumerate(strict_exp_norm):
        print(f"    [{i}] source_norm='{t['source_norm']}', relation_norm='{t['relation_norm']}', target_norm='{t['target_norm']}'")
    
    print("\n🔍 Relaxed Normalizer:")
    print(f"  Config: {relaxed_norm.config}")
    relaxed_pred_norm = [relaxed_norm.normalize_triplet(t) for t in predicted]
    relaxed_exp_norm = [relaxed_norm.normalize_triplet(t) for t in expected]
    
    print(f"\n  Predicted normalized:")
    for i, t in enumerate(relaxed_pred_norm):
        print(f"    [{i}] source_norm='{t['source_norm']}', relation_norm='{t['relation_norm']}', target_norm='{t['target_norm']}'")
    
    print(f"\n  Expected normalized:")
    for i, t in enumerate(relaxed_exp_norm):
        print(f"    [{i}] source_norm='{t['source_norm']}', relation_norm='{t['relation_norm']}', target_norm='{t['target_norm']}'")
    
    # === MATCHING MATRIX ===
    print("\n" + "=" * 80)
    print("RELAXED_1_1 MATCHING MATRIX")
    print("=" * 80)
    print("\nMatrix: predicted × expected")
    print("Legend: ✅=match, ❌=mismatch")
    print()
    
    for p_i, p in enumerate(relaxed_pred_norm):
        for e_i, e in enumerate(relaxed_exp_norm):
            src_match = p['source_norm'] == e['source_norm']
            rel_match = p['relation_norm'] == e['relation_norm']
            tgt_match = p['target_norm'] == e['target_norm']
            overall = src_match and rel_match and tgt_match
            
            symbol = "✅" if overall else "❌"
            print(f"  [{p_i},{e_i}] {symbol}")
            print (f"    source: '{p['source_norm']}' == '{e['source_norm']}' → {src_match}")
            print(f"    relation: '{p['relation_norm']}' == '{e['relation_norm']}' → {rel_match}")
            print(f"    target: '{p['target_norm']}' == '{e['target_norm']}' → {tgt_match}")
    
    # === TAXONOMY ANALYSIS ===
    print("\n" + "=" * 80)
    print("TAXONOMY ERROR CLASSIFICATION")
    print("=" * 80)
    
    relaxed_tax = classify_errors(
        expected_triplets=expected,
        predicted_triplets=predicted,
        false_positives=relaxed_metrics['fp_triplets'],
        false_negatives=relaxed_metrics['fn_triplets'],
        normalizer=relaxed_norm
    )
    
    print(f"\nRelaxed Taxonomy Errors:")
    print(f"  Counts: {relaxed_tax['counts']}")
    print(f"\nRelaxed Error Pairs ({len(relaxed_tax['pairs'])}):")
    for pair in relaxed_tax['pairs']:
        print(f"    Event: {pair['event']}, Type: {pair['error_type']}")
        print(f"    Expected: {pair['expected']}")
        print(f"    Predicted: {pair['predicted']}")
        print(f"    Notes: {pair['notes']}")
        print()
    
    # === INVARIANT CHECKS ===
    print("=" * 80)
    print("INVARIANT CHECKS")
    print("=" * 80)
    
    inv1 = strict_metrics['tp'] == len(expected) and strict_metrics['fp'] == 0 and strict_metrics['fn'] == 0
    inv2_tp = relaxed_metrics['tp'] >= strict_metrics['tp']
    inv2_fp = relaxed_metrics['fp'] <= strict_metrics['fp']
    inv2_fn = relaxed_metrics['fn'] <= strict_metrics['fn']
    
    print(f"\n✅ Invariant-1: strict perfect → relaxed perfect")
    print(f"   Strict perfect (tp={len(expected)}, fp=0, fn=0): {inv1}")
    if inv1:
        print(f"   Expected relaxed (tp={len(expected)}, fp=0, fn=0)")
        print(f"   Actual relaxed (tp={relaxed_metrics['tp']}, fp={relaxed_metrics['fp']}, fn={relaxed_metrics['fn']})")
        print(f"   ❌ VIOLATION!" if not (relaxed_metrics['tp'] == len(expected) and relaxed_metrics['fp'] == 0 and relaxed_metrics['fn'] == 0) else "   ✅ OK")
    
    print(f"\n✅ Invariant-2: relaxed should be >= strict")
    print(f"   relaxed_tp ({relaxed_metrics['tp']}) >= strict_tp ({strict_metrics['tp']}): {'✅' if inv2_tp else '❌ VIOLATION'}")
    print(f"   relaxed_fp ({relaxed_metrics['fp']}) <= strict_fp ({strict_metrics['fp']}): {'✅' if inv2_fp else '❌ VIOLATION'}")
    print(f"   relaxed_fn ({relaxed_metrics['fn']}) <= strict_fn ({strict_metrics['fn']}): {'✅' if inv2_fn else '❌ VIOLATION'}")
    
    # === CONCLUSION ===
    print("\n" + "=" * 80)
    print("CONCLUSION")
    print("=" * 80)
    print()
    if not inv1:
        print("⚠️  Strict mode is not perfect, so invariant checks may not apply.")
    elif relaxed_metrics['tp'] < strict_metrics['tp']:
        print("🔴 CRITICAL BUG: Relaxed mode produces WORSE results than strict!")
        print("   This violates the fundamental assumption that relaxed is a superset of strict.")
    else:
        print("✅ Metrics are consistent.")


if __name__ == "__main__":
    diagnose_case("CASE_B_001_EN")
