"""Quick test to check normalizer behavior."""
import sys
sys.path.insert(0, 'd:/python_project/PharmaRec')

from src.evaluation.normalizer import strict_normalizer, relaxed_1_1_normalizer

print("=" * 60)
print("NORMALIZER DIAGNOSTICS")
print("=" * 60)

sn = strict_normalizer()
rn = relaxed_1_1_normalizer()

print("\n📋 Config Comparison:")
print(f"Strict config: {sn.config}")
print(f"Relaxed config: {rn.config}")

print("\n🧪 Test: 'SARS-CoV-2' vs 'SARS-CoV-2 infection'")
print("-" * 60)

s1 = sn.normalize_entity('SARS-CoV-2')
s2 = sn.normalize_entity('SARS-CoV-2 infection')
print(f"Strict 'SARS-CoV-2':           '{s1}'")
print(f"Strict 'SARS-CoV-2 infection': '{s2}'")
print(f"Strict match: {s1 == s2} ({'✅' if s1 == s2 else '❌'})")

print()

r1 = rn.normalize_entity('SARS-CoV-2')
r2 = rn.normalize_entity('SARS-CoV-2 infection')
print(f"Relaxed 'SARS-CoV-2':           '{r1}'")
print(f"Relaxed 'SARS-CoV-2 infection': '{r2}'")
print(f"Relaxed match: {r1 == r2} ({'✅' if r1 == r2 else '❌'})")

print("\n🔍 Full Triplet Normalization:")
print("-" * 60)

from src.evaluation.metrics import calculate_graph_metrics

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

# Test normalized triplets
exp_norm_s = sn.normalize_triplet(expected[0])
pred_norm_s = sn.normalize_triplet(predicted[0])

print("Strict normalized:")
print(f"  Expected: {exp_norm_s}")
print(f"  Predicted: {pred_norm_s}")
print(f"  Match: {exp_norm_s['target_norm'] == pred_norm_s['target_norm']}")

exp_norm_r = rn.normalize_triplet(expected[0])
pred_norm_r = rn.normalize_triplet(predicted[0])

print("\nRelaxed normalized:")
print(f"  Expected: {exp_norm_r}")
print(f"  Predicted: {pred_norm_r}")
print(f"  Match: {exp_norm_r['target_norm'] == pred_norm_r['target_norm']}")

print("\n📊 Metrics:")
print("-" * 60)

strict_metrics = calculate_graph_metrics(
    predicted, expected,
    match_mode=None,
    use_semantic=False,
    use_deepeval=False,
    return_details=True
)

relaxed_metrics = calculate_graph_metrics(
    predicted, expected,
    match_mode="relaxed_1_1",
    normalizer=rn,
    return_details=True
)

print(f"Strict:  TP={strict_metrics['tp']}, FP={strict_metrics['fp']}, FN={strict_metrics['fn']}, F1={strict_metrics['graph_f1']:.3f}")
print(f"Relaxed: TP={relaxed_metrics['tp']}, FP={relaxed_metrics['fp']}, FN={relaxed_metrics['fn']}, F1={relaxed_metrics['graph_f1']:.3f}")

print("\n✅ Expected after fix:")
print("  Both should have TP=1, FP=0, FN=0, F1=1.0")
print(f"\n🎯 Result: {'PASS ✅' if strict_metrics['tp'] == 1 and relaxed_metrics['tp'] == 1 else 'FAIL ❌'}")
