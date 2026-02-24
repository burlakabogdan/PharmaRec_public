
================================================================================
  1. Overall metrics  (mean ± std)  — AGENTIC vs BASELINE
================================================================================

  strict_graph_f1:
                       mean    std  median
method
AGENTIC            0.5975 0.4110  0.6667
BASELINE_ZERO_SHOT 0.4417 0.4294  0.5000

  strict_graph_precision:
                       mean    std  median
method
AGENTIC            0.6110 0.4290  0.8333
BASELINE_ZERO_SHOT 0.4556 0.4435  0.5000

  strict_graph_recall:
                       mean    std  median
method
AGENTIC            0.6111 0.4204  0.6667
BASELINE_ZERO_SHOT 0.4389 0.4318  0.5000

  strict_fp_count:
                       mean    std  median
method
AGENTIC            0.8167 1.0655  0.5000
BASELINE_ZERO_SHOT 0.7667 0.5928  1.0000

  cost_usd:
                       mean    std  median
method
AGENTIC            0.0531 0.1010  0.0073
BASELINE_ZERO_SHOT 0.0210 0.0344  0.0035

================================================================================
  2. Per-provider  F1 / Precision / Recall / FP / Cost  (mean)
================================================================================
                                      F1   Prec    Rec     FP  Cost_total  Cost_per_case
provider_short method
GPT-5-Mini     AGENTIC            0.5948 0.5774 0.6806 1.2500      0.0700         0.0058
               BASELINE_ZERO_SHOT 0.5000 0.4861 0.5278 0.8333      0.0343         0.0029
GPT-5.2-Pro    AGENTIC            0.6587 0.7000 0.6528 0.7500      2.6623         0.2219
               BASELINE_ZERO_SHOT 0.5417 0.5694 0.5278 0.6667      1.0358         0.0863
Gemini-3-Flash AGENTIC            0.7560 0.7500 0.7639 0.5000      0.0608         0.0051
               BASELINE_ZERO_SHOT 0.4861 0.4861 0.4861 0.7500      0.0357         0.0030
Gemini-3-Pro   AGENTIC            0.5060 0.5278 0.5000 0.8333      0.3460         0.0288
               BASELINE_ZERO_SHOT 0.3750 0.4028 0.3611 0.8333      0.1307         0.0109
LLaMA-3.3-70B  AGENTIC            0.4722 0.5000 0.4583 0.7500      0.0486         0.0041
               BASELINE_ZERO_SHOT 0.3056 0.3333 0.2917 0.7500      0.0226         0.0019

================================================================================
  3. Per-category  mean F1  (AGENTIC vs BASELINE, across all providers)
================================================================================
method               AGENTIC  BASELINE_ZERO_SHOT   delta
category
DIRECT_EXTRACTION     0.6133              0.7000 -0.0867
HARD_NEGATIVE         0.5500              0.0500  0.5000
CONDITIONAL_LOGIC     0.8000              0.2000  0.6000
MULTI_HOP_REASONING   0.5719              0.6333 -0.0614
SIDE_EFFECTS          1.0000              1.0000  0.0000
MONITORING            0.9000              0.9333 -0.0333
RISK                  0.0000              0.0000  0.0000
INTERACTIONS          0.2000              0.2000  0.0000

  Merge OK: 60 pairs = 5 providers × 12 cases

================================================================================
  4. PRIMARY: mixed-effects model  (all 120 obs)
================================================================================

  strict_graph_f1: [MLE on boundary]
    method[agentic] coef = +0.1559  SE = 0.0552
    95% CI(coef): [0.0477, 0.2641]
    p(two-sided) = 0.004752  **
    p(one-sided) = 0.002376  **

  strict_graph_precision:
    method[agentic] coef = +0.1555  SE = 0.0561
    95% CI(coef): [0.0455, 0.2655]
    p(two-sided) = 0.005600  **
    p(one-sided) = 0.002800  **

  strict_graph_recall: [MLE on boundary]
    method[agentic] coef = +0.1722  SE = 0.0546
    95% CI(coef): [0.0652, 0.2792]
    p(two-sided) = 0.001609  **
    p(one-sided) = 0.000805  ***

================================================================================
  4b. ROBUSTNESS: permutation sign-flip on case-level Δ  (H1: Δ_case > 0)
================================================================================
  strict_graph_f1: observed Δ_case=+0.1559  perm-p=0.163884  ns
  strict_graph_precision: observed Δ_case=+0.1555  perm-p=0.179782  ns
  strict_graph_recall: observed Δ_case=+0.1722  perm-p=0.112089  ns

================================================================================
  5. Per-provider paired test on F1  (n=12 cases each)
================================================================================
      provider  n  F1_ag  F1_bs  delta      t    p_t sig_t       W    p_W sig_W
Gemini-3-Flash 12 0.7560 0.4861 0.2698 1.8707 0.0441     * 23.5000 0.0625    ns
  Gemini-3-Pro 12 0.5060 0.3750 0.1310 1.0874 0.1501    ns  7.0000 0.2500    ns
 LLaMA-3.3-70B 12 0.4722 0.3056 0.1667 1.4832 0.0830    ns  3.0000 0.2500    ns
    GPT-5-Mini 12 0.5948 0.5000 0.0948 0.7262 0.2414    ns 18.5000 0.4805    ns
   GPT-5.2-Pro 12 0.6587 0.5417 0.1171 0.9550 0.1801    ns  9.0000 0.3750    ns

================================================================================
  6. Per-category paired test on F1  (EXPLORATORY — pseudo-replication risk; Holm-corrected)
================================================================================
                      n  F1_ag  F1_bs   delta       t  p_raw  p_holm  sig
category
DIRECT_EXTRACTION    10 0.6133 0.7000 -0.0867 -1.3823 0.8999  1.0000   ns
HARD_NEGATIVE        10 0.5500 0.0500  0.5000  3.0000 0.0075  0.0374    *
CONDITIONAL_LOGIC    10 0.8000 0.2000  0.6000  3.6742 0.0026  0.0154    *
MULTI_HOP_REASONING  10 0.5719 0.6333 -0.0614 -1.1586 0.8618  1.0000   ns
SIDE_EFFECTS          5 1.0000 1.0000  0.0000     NaN    NaN     NaN  n/a
MONITORING            5 0.9000 0.9333 -0.0333 -1.0000 0.8130  1.0000   ns
RISK                  5 0.0000 0.0000  0.0000     NaN    NaN     NaN  n/a
INTERACTIONS          5 0.2000 0.2000  0.0000  0.0000 0.5000  1.0000   ns

================================================================================
  7. Win / Tie / Loss  (AGENTIC vs BASELINE per provider×case)
================================================================================
  Total pairs: 60
  Win  (AG > BS): 14
  Tie  (AG = BS): 34
  Loss (AG < BS): 12

  Per-provider W/T/L:
  f1_result       Loss  Tie  Win
provider
GPT-5-Mini         5    4    3
GPT-5.2-Pro        3    7    2
Gemini-3-Flash     2    5    5
Gemini-3-Pro       2    8    2
LLaMA-3.3-70B      0   10    2

================================================================================
  8. Cost analysis  (USD per 12 cases)
================================================================================
                                   total_usd  per_case_usd
provider_short method
GPT-5-Mini     AGENTIC                0.0701        0.0058
               BASELINE_ZERO_SHOT     0.0343        0.0029
GPT-5.2-Pro    AGENTIC                2.6623        0.2219
               BASELINE_ZERO_SHOT     1.0358        0.0863
Gemini-3-Flash AGENTIC                0.0608        0.0051
               BASELINE_ZERO_SHOT     0.0357        0.0030
Gemini-3-Pro   AGENTIC                0.3460        0.0288
               BASELINE_ZERO_SHOT     0.1307        0.0109
LLaMA-3.3-70B  AGENTIC                0.0486        0.0041
               BASELINE_ZERO_SHOT     0.0226        0.0019

  Mean cost ratio (agentic / baseline): 2.19x

================================================================================
  9. LaTeX: Provider × Method → mean F1
================================================================================
\begin{table}
\caption{Mean Strict-Graph F1 by Provider and Method}
\label{tab:f1_provider}
\begin{tabular}{lrrr}
\toprule
method & AGENTIC & BASELINE_ZERO_SHOT & Δ F1 \\
provider_short &  &  &  \\
\midrule
GPT-5-Mini & 0.594800 & 0.500000 & 0.094800 \\
GPT-5.2-Pro & 0.658700 & 0.541700 & 0.117000 \\
Gemini-3-Flash & 0.756000 & 0.486100 & 0.269900 \\
Gemini-3-Pro & 0.506000 & 0.375000 & 0.131000 \\
LLaMA-3.3-70B & 0.472200 & 0.305600 & 0.166600 \\
\bottomrule
\end{tabular}
\end{table}


================================================================================
  10. LaTeX: Category × Method → mean F1
================================================================================
\begin{table}
\caption{Mean Strict-Graph F1 by Category and Method}
\label{tab:f1_category}
\begin{tabular}{lrrr}
\toprule
method & AGENTIC & BASELINE_ZERO_SHOT & delta \\
category &  &  &  \\
\midrule
DIRECT_EXTRACTION & 0.613300 & 0.700000 & -0.086700 \\
HARD_NEGATIVE & 0.550000 & 0.050000 & 0.500000 \\
CONDITIONAL_LOGIC & 0.800000 & 0.200000 & 0.600000 \\
MULTI_HOP_REASONING & 0.571900 & 0.633300 & -0.061400 \\
SIDE_EFFECTS & 1.000000 & 1.000000 & 0.000000 \\
MONITORING & 0.900000 & 0.933300 & -0.033300 \\
RISK & 0.000000 & 0.000000 & 0.000000 \\
INTERACTIONS & 0.200000 & 0.200000 & 0.000000 \\
\bottomrule
\end{tabular}
\end{table}


================================================================================
  11. F1 heatmap  (Provider × Category, AGENTIC only)
================================================================================
category        DIRECT_EXTRACTION  HARD_NEGATIVE  CONDITIONAL_LOGIC  MULTI_HOP_REASONING  SIDE_EFFECTS  MONITORING   RISK  INTERACTIONS 
provider_short
GPT-5-Mini                 0.7333         0.5000             1.0000               0.5857        1.0000      0.5000 0.0000        0.0000 
GPT-5.2-Pro                0.6667         0.5000             1.0000               0.5357        1.0000      1.0000 0.0000        0.5000 
Gemini-3-Flash             0.7500         0.7500             1.0000               0.7857        1.0000      1.0000 0.0000        0.5000 
Gemini-3-Pro               0.5833         0.5000             0.5000               0.4524        1.0000      1.0000 0.0000        0.0000 
LLaMA-3.3-70B              0.3333         0.5000             0.5000               0.5000        1.0000      1.0000 0.0000        0.0000 

  Saved: d:\python_project\PharmaRec\results\data-for-artilce\per_case_pairs.csv
  Saved: d:\python_project\PharmaRec\results\data-for-artilce\stat_summary.json

