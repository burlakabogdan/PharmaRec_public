import pandas as pd
from pathlib import Path

BASELINE = Path("results/baseline_results.csv")
AGENTIC  = Path("results/agentic_results.csv")

def main():
    b = pd.read_csv(BASELINE)
    a = pd.read_csv(AGENTIC)

    key = ["provider", "case_id"]

    # strict as primary
    cols = [
        "graph_precision", "graph_recall", "graph_f1",
        "relaxed_1_1_graph_f1",

        "strict_tp_count", "strict_fp_count", "strict_fn_count",
        "relaxed_1_1_tp_count", "relaxed_1_1_fp_count", "relaxed_1_1_fn_count",

        "cost_usd", "llm_calls", "total_tokens",

        "strict_entity_errors", "strict_relation_errors", "strict_numeric_errors", "strict_other_errors",
        "relaxed_entity_errors", "relaxed_relation_errors", "relaxed_numeric_errors", "relaxed_other_errors",
    ]

    # defensive: keep only columns that exist in both
    common_cols = [c for c in cols if c in b.columns and c in a.columns]
    missing_b = [c for c in cols if c not in b.columns]
    missing_a = [c for c in cols if c not in a.columns]

    if missing_b:
        print("[WARN] Missing in baseline:", missing_b)
    if missing_a:
        print("[WARN] Missing in agentic:", missing_a)

    m = b[key + common_cols].merge(a[key + common_cols], on=key, suffixes=("_base", "_agent"))

    for c in common_cols:
        m[c + "_delta"] = m[c + "_agent"] - m[c + "_base"]

    # Top +/− by strict F1
    if "graph_f1_delta" in m.columns:
        show = key + [
            "graph_f1_base","graph_f1_agent","graph_f1_delta",
            "strict_fp_count_base","strict_fp_count_agent",
            "strict_fn_count_base","strict_fn_count_agent",
            "cost_usd_base","cost_usd_agent",
        ]
        show = [c for c in show if c in m.columns]

        print("\nTOP +F1 (strict)")
        print(m.sort_values("graph_f1_delta", ascending=False)[show].head(10).to_string(index=False))

        print("\nTOP -F1 (strict)")
        print(m.sort_values("graph_f1_delta", ascending=True)[show].head(10).to_string(index=False))
    else:
        print("[ERROR] graph_f1 not present; cannot rank deltas.")

    # Provider-level aggregates
    agg_cols = [c for c in [
        "graph_f1_base","graph_f1_agent","graph_f1_delta",
        "cost_usd_base","cost_usd_agent","cost_usd_delta",
        "llm_calls_base","llm_calls_agent",
        "total_tokens_base","total_tokens_agent",
    ] if c in m.columns]

    if agg_cols:
        agg = m.groupby("provider")[agg_cols].mean().sort_values("graph_f1_delta", ascending=False)
        print("\nAGG (mean per provider)")
        print(agg.to_string())
    else:
        print("[WARN] No aggregate columns found.")

if __name__ == "__main__":
    main()
