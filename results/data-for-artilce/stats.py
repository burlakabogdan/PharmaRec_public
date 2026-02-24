"""
Statistical analysis of PharmaRec experiment results.
Compares AGENTIC (Graph-based multi-agent) vs BASELINE_ZERO_SHOT across LLM providers.

Design:  12 cases × 5 providers × 2 methods  →  60 paired observations.
         Observations are NOT independent (crossed: same case across providers,
         same provider across cases).

Primary analysis:   linear mixed-effects  metric ~ method + (1|case_id) + vc(provider).
Robustness:         case-level permutation sign-flip test (n=12).

Input:  agentic.csv, base.csv  (semicolon-separated, same directory)
Output: console tables + stat_summary.json + per_case_pairs.csv
"""

import json
import warnings
import numpy as np
import pandas as pd
from pathlib import Path
from scipy import stats as sp
from statsmodels.stats.multitest import multipletests

try:
    import statsmodels.formula.api as smf
    HAS_MIXED = True
except ImportError:
    HAS_MIXED = False
    warnings.warn("statsmodels not installed — mixed-effects analysis will be skipped.")

pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 200)
pd.set_option("display.float_format", lambda x: f"{x:.4f}")

DATA_DIR = Path(__file__).parent

PROVIDER_SHORT = {
    "openai:gpt-5.2-pro-2025-12-11": "GPT-5.2-Pro",
    "google:gemini-3-pro-preview":    "Gemini-3-Pro",
    "openai:gpt-5-mini-2025-08-07":   "GPT-5-Mini",
    "google:gemini-3-flash-preview":   "Gemini-3-Flash",
    "groq:llama-3.3-70b-versatile":    "LLaMA-3.3-70B",
}

CATEGORY_ORDER = [
    "DIRECT_EXTRACTION", "HARD_NEGATIVE", "CONDITIONAL_LOGIC",
    "MULTI_HOP_REASONING", "SIDE_EFFECTS", "MONITORING",
    "RISK", "INTERACTIONS",
]

METRICS = ["strict_graph_f1", "strict_graph_precision", "strict_graph_recall"]

SEED = 42
BOOT_N = 50_000
ALPHA = 0.05


# ── helpers ───────────────────────────────────────────────────────────
def _load(filename: str) -> pd.DataFrame:
    raw = pd.read_csv(DATA_DIR / filename, sep=";", engine="python", encoding="utf-8-sig")
    raw = raw.loc[:, ~raw.columns.str.startswith("Unnamed")]
    raw.columns = raw.columns.str.strip()
    need = ["provider", "method", "case_id", "category",
            "strict_fp_count", "strict_graph_precision",
            "strict_graph_recall", "strict_graph_f1", "cost_usd"]
    for c in need:
        if c not in raw.columns:
            raise KeyError(f"Missing column '{c}' in {filename}")
    raw = raw[need].copy()
    raw["strict_fp_count"] = raw["strict_fp_count"].astype(int)
    for c in ["strict_graph_precision", "strict_graph_recall", "strict_graph_f1", "cost_usd"]:
        raw[c] = pd.to_numeric(raw[c], errors="coerce")
    raw["provider_short"] = raw["provider"].map(PROVIDER_SHORT)
    return raw


def _section(title: str):
    w = 80
    print(f"\n{'=' * w}")
    print(f"  {title}")
    print(f"{'=' * w}")


def _pval_stars(p: float) -> str:
    if np.isnan(p):
        return "n/a"
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return "ns"


def _bootstrap_ci(data: np.ndarray, func=np.mean, n_boot=BOOT_N,
                   confidence=0.95, seed=SEED) -> tuple:
    rng = np.random.default_rng(seed)
    stats = np.array([func(rng.choice(data, size=len(data), replace=True))
                      for _ in range(n_boot)])
    lo = (1 - confidence) / 2
    return float(np.percentile(stats, lo * 100)), float(np.percentile(stats, (1 - lo) * 100))


def _cohens_dz(x: np.ndarray, y: np.ndarray) -> float:
    d = x - y
    return float(d.mean() / d.std(ddof=1)) if d.std(ddof=1) > 0 else 0.0


def _p_one_sided(p_two: float, est: float) -> float:
    """Correct one-sided p from two-sided p (H1: effect > 0)."""
    if np.isnan(p_two):
        return np.nan
    return (p_two / 2) if est > 0 else (1 - p_two / 2)


# ── main ──────────────────────────────────────────────────────────────
def main():
    ag = _load("agentic.csv")
    bs = _load("base.csv")
    df = pd.concat([ag, bs], ignore_index=True)

    # ── 1. Overall per-method ─────────────────────────────────────────
    _section("1. Overall metrics  (mean ± std)  — AGENTIC vs BASELINE")
    for m in METRICS + ["strict_fp_count", "cost_usd"]:
        tbl = df.groupby("method")[m].agg(["mean", "std", "median"])
        print(f"\n  {m}:")
        print(f"  {tbl.to_string()}")

    # ── 2. Per-provider summary ───────────────────────────────────────
    _section("2. Per-provider  F1 / Precision / Recall / FP / Cost  (mean)")
    pvt = (
        df.groupby(["provider_short", "method"])
        .agg(
            F1=("strict_graph_f1", "mean"),
            Prec=("strict_graph_precision", "mean"),
            Rec=("strict_graph_recall", "mean"),
            FP=("strict_fp_count", "mean"),
            Cost_total=("cost_usd", "sum"),
            Cost_per_case=("cost_usd", "mean"),
        )
        .round(4)
    )
    print(pvt.to_string())

    # ── 3. Per-category mean F1 ───────────────────────────────────────
    _section("3. Per-category  mean F1  (AGENTIC vs BASELINE, across all providers)")
    cat_pvt = (
        df.groupby(["category", "method"])["strict_graph_f1"]
        .mean()
        .unstack("method")
        .reindex(CATEGORY_ORDER)
    )
    cat_pvt["delta"] = cat_pvt.get("AGENTIC", 0) - cat_pvt.get("BASELINE_ZERO_SHOT", 0)
    print(cat_pvt.round(4).to_string())

    # ── 4. Paired merge (provider × case_id) ─────────────────────────
    merged = ag.merge(
        bs, on=["provider", "case_id"],
        suffixes=("_ag", "_bs"),
    )
    # Validate category consistency before dropping duplicate
    if not (merged["category_ag"].astype(str).values == merged["category_bs"].astype(str).values).all():
        bad = merged.loc[
            merged["category_ag"].astype(str) != merged["category_bs"].astype(str),
            ["provider", "case_id", "category_ag", "category_bs"],
        ]
        raise ValueError(f"Category mismatch between agentic/base for some pairs:\n{bad.head(20)}")
    merged = merged.rename(columns={"category_ag": "category"}).drop(columns=["category_bs"])
    # Validate: exactly one row per (provider, case_id)
    dup_check = merged.groupby(["provider", "case_id"]).size()
    assert dup_check.max() == 1, (
        f"Duplicate (provider, case_id) after merge! Max count = {dup_check.max()}"
    )
    n_pairs = len(merged)
    n_providers = merged["provider"].nunique()
    n_cases = merged["case_id"].nunique()
    print(f"\n  Merge OK: {n_pairs} pairs = {n_providers} providers × {n_cases} cases")
    assert n_pairs == n_providers * n_cases, "Incomplete crossed design!"

    # Compute deltas at pair level
    for m in METRICS:
        merged[f"{m}_delta"] = merged[f"{m}_ag"] - merged[f"{m}_bs"]

    # ══════════════════════════════════════════════════════════════════
    #  PRIMARY: linear mixed-effects  metric ~ method + (1|case) + (1|provider)
    # ══════════════════════════════════════════════════════════════════
    summary = {}
    _section("4. PRIMARY: mixed-effects model  (all {} obs)".format(n_pairs * 2))
    if HAS_MIXED:
        long = pd.concat([
            merged[["provider", "case_id"]].assign(
                method="agentic", **{m: merged[f"{m}_ag"] for m in METRICS}),
            merged[["provider", "case_id"]].assign(
                method="baseline", **{m: merged[f"{m}_bs"] for m in METRICS}),
        ], ignore_index=True)
        long["method"] = pd.Categorical(long["method"], categories=["baseline", "agentic"])

        for metric in METRICS:
            try:
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always")
                    md = smf.mixedlm(
                        f"{metric} ~ method",
                        data=long,
                        groups=long["case_id"],
                        re_formula="1",
                        vc_formula={"provider": "0 + C(provider)"},
                    )
                    res = md.fit(reml=True)
                coef = res.params.get("method[T.agentic]", np.nan)
                pval = res.pvalues.get("method[T.agentic]", np.nan)
                se   = res.bse.get("method[T.agentic]", np.nan)
                ci_lo = coef - 1.96 * se
                ci_hi = coef + 1.96 * se
                boundary = any("boundary" in str(w.message).lower() for w in caught)
                flag = " [MLE on boundary]" if boundary else ""
                print(f"\n  {metric}:{flag}")
                print(f"    method[agentic] coef = {coef:+.4f}  SE = {se:.4f}")
                print(f"    95% CI(coef): [{ci_lo:.4f}, {ci_hi:.4f}]")
                p_one = _p_one_sided(pval, coef)
                print(f"    p(two-sided) = {pval:.6f}  {_pval_stars(pval)}")
                print(f"    p(one-sided) = {p_one:.6f}  {_pval_stars(p_one)}")
                summary[f"{metric}_mixed"] = {
                    "analysis": "PRIMARY",
                    "model": "metric ~ method + (1|case_id) + vc(provider)",
                    "coef": float(coef), "se": float(se),
                    "ci_95": [float(ci_lo), float(ci_hi)],
                    "p_two_sided": float(pval),
                    "p_one_sided": float(p_one),
                    "mle_boundary": boundary,
                }
            except Exception as e:
                print(f"\n  {metric}: MixedLM failed — {e}")
    else:
        print("  Skipped (statsmodels not installed).")

    # ── 4b. ROBUSTNESS: case-level permutation sign-flip (n=12) ──────
    _section("4b. ROBUSTNESS: permutation sign-flip on case-level Δ  (H1: Δ_case > 0)")
    N_PERM = 10_000
    rng_perm = np.random.default_rng(SEED)
    for metric in METRICS:
        delta_col = f"{metric}_delta"
        d_case = merged.groupby("case_id")[delta_col].mean().to_numpy()  # n=12
        obs = d_case.mean()
        signs = rng_perm.choice([-1, 1], size=(N_PERM, len(d_case)))
        perm = (signs * d_case[np.newaxis, :]).mean(axis=1)
        perm_p = (np.sum(perm >= obs) + 1) / (N_PERM + 1)
        print(f"  {metric}: observed Δ_case={obs:+.4f}  perm-p={perm_p:.6f}  {_pval_stars(perm_p)}")
        if f"{metric}_mixed" in summary:
            summary[f"{metric}_mixed"]["permutation_case_level_p"] = float(perm_p)

    # ── 5. Per-provider paired t-test on F1 (n=12 per provider — valid) ──
    _section("5. Per-provider paired test on F1  (n={} cases each)".format(n_cases))
    rows = []
    for prov, grp in merged.groupby("provider"):
        x = grp["strict_graph_f1_ag"].to_numpy()
        y = grp["strict_graph_f1_bs"].to_numpy()
        d = x - y
        t_stat, t_p = sp.ttest_rel(x, y, alternative="greater")
        w_stat, w_p = sp.wilcoxon(d, alternative="greater", zero_method="wilcox")
        rows.append({
            "provider": PROVIDER_SHORT.get(prov, prov),
            "n": len(grp),
            "F1_ag": x.mean(),
            "F1_bs": y.mean(),
            "delta": d.mean(),
            "t": t_stat,
            "p_t": t_p,
            "sig_t": _pval_stars(t_p),
            "W": w_stat,
            "p_W": w_p,
            "sig_W": _pval_stars(w_p),
        })
    prov_df = pd.DataFrame(rows)
    print(prov_df.to_string(index=False))

    # ── 6. Per-category paired t-test on F1 (with Holm correction) ────
    _section("6. Per-category paired test on F1  (EXPLORATORY — pseudo-replication risk; Holm-corrected)")
    cat_rows = []
    raw_pvals = []
    for cat, grp in merged.groupby("category"):
        x = grp["strict_graph_f1_ag"].to_numpy()
        y = grp["strict_graph_f1_bs"].to_numpy()
        d = x - y
        if d.std() > 0 and len(x) >= 2:
            t_stat, t_p = sp.ttest_rel(x, y, alternative="greater")
        else:
            t_stat, t_p = np.nan, np.nan
        cat_rows.append({
            "category": cat, "n": len(grp),
            "F1_ag": x.mean(), "F1_bs": y.mean(),
            "delta": d.mean(), "t": t_stat, "p_raw": t_p,
        })
        raw_pvals.append(t_p)
    cat_df = pd.DataFrame(cat_rows).set_index("category").reindex(CATEGORY_ORDER)
    # Holm correction for multiple comparisons
    valid_mask = ~np.isnan(cat_df["p_raw"].values)
    p_adj = np.full(len(cat_df), np.nan)
    if valid_mask.sum() > 0:
        _, p_adj[valid_mask], _, _ = multipletests(
            cat_df["p_raw"].values[valid_mask], alpha=ALPHA, method="holm"
        )
    cat_df["p_holm"] = p_adj
    cat_df["sig"] = cat_df["p_holm"].apply(_pval_stars)
    print(cat_df.to_string())
    summary["per_category_f1_note"] = {
        "label": "EXPLORATORY",
        "reason": "pseudo-replication risk: provider×case pairs within category are not independent (crossed design)"
    }

    # ── 7. Win / Tie / Loss ───────────────────────────────────────────
    _section("7. Win / Tie / Loss  (AGENTIC vs BASELINE per provider×case)")
    merged["f1_result"] = np.where(
        merged["strict_graph_f1_ag"] > merged["strict_graph_f1_bs"], "Win",
        np.where(merged["strict_graph_f1_ag"] == merged["strict_graph_f1_bs"], "Tie", "Loss"),
    )
    wtl = merged["f1_result"].value_counts()
    print(f"  Total pairs: {n_pairs}")
    print(f"  Win  (AG > BS): {wtl.get('Win', 0)}")
    print(f"  Tie  (AG = BS): {wtl.get('Tie', 0)}")
    print(f"  Loss (AG < BS): {wtl.get('Loss', 0)}")

    wtl_prov = (
        merged.groupby([merged["provider"].map(PROVIDER_SHORT), "f1_result"])
        .size().unstack(fill_value=0)
    )
    print("\n  Per-provider W/T/L:")
    print(f"  {wtl_prov.to_string()}")

    # ── 8. Cost analysis ──────────────────────────────────────────────
    _section("8. Cost analysis  (USD per 12 cases)")
    cost_tbl = (
        df.groupby(["provider_short", "method"])["cost_usd"]
        .agg(["sum", "mean"])
        .rename(columns={"sum": "total_usd", "mean": "per_case_usd"})
        .round(6)
    )
    print(cost_tbl.to_string())

    merged["cost_ratio"] = merged["cost_usd_ag"] / merged["cost_usd_bs"].replace(0, np.nan)
    print(f"\n  Mean cost ratio (agentic / baseline): {merged['cost_ratio'].mean():.2f}x")

    # ── 9. LaTeX tables ───────────────────────────────────────────────
    _section("9. LaTeX: Provider × Method → mean F1")
    latex_pvt = (
        df.groupby(["provider_short", "method"])["strict_graph_f1"]
        .mean().unstack("method").round(4)
    )
    latex_pvt["Δ F1"] = (latex_pvt.get("AGENTIC", 0)
                          - latex_pvt.get("BASELINE_ZERO_SHOT", 0)).round(4)
    print(latex_pvt.to_latex(
        caption="Mean Strict-Graph F1 by Provider and Method",
        label="tab:f1_provider",
    ))

    _section("10. LaTeX: Category × Method → mean F1")
    print(cat_pvt.round(4).to_latex(
        caption="Mean Strict-Graph F1 by Category and Method",
        label="tab:f1_category",
    ))

    # ── 11. F1 heatmap data (agentic only) ───────────────────────────
    _section("11. F1 heatmap  (Provider × Category, AGENTIC only)")
    heat = (
        ag.groupby(["provider_short", "category"])["strict_graph_f1"]
        .mean().unstack("category")
        .reindex(columns=CATEGORY_ORDER).round(4)
    )
    print(heat.to_string())

    # ── Save artefacts ────────────────────────────────────────────────
    pairs_out = DATA_DIR / "per_case_pairs.csv"
    summary_out = DATA_DIR / "stat_summary.json"

    merged_export = merged[
        ["provider", "case_id", "category",
         "strict_graph_f1_ag", "strict_graph_f1_bs", "strict_graph_f1_delta",
         "strict_graph_precision_ag", "strict_graph_precision_bs",
         "strict_graph_recall_ag", "strict_graph_recall_bs",
         "cost_usd_ag", "cost_usd_bs", "f1_result"]
    ].copy()
    merged_export.to_csv(pairs_out, index=False)

    with open(summary_out, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2, default=str)

    print(f"\n  Saved: {pairs_out}")
    print(f"  Saved: {summary_out}")

    print("\n✅  Analysis complete.")


if __name__ == "__main__":
    main()
