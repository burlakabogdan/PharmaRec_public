import pandas as pd
import numpy as np
from scipy import stats
import argparse
import os
import sys

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

def analyze_results(csv_path: str):
    if not os.path.exists(csv_path):
        print(f"Error: File {csv_path} not found.")
        return

    df = pd.read_csv(csv_path)
    
    # Metrics to analyze
    metrics = [
        "medical_accuracy_score", 
        "faithfulness_score", 
        "context_precision_score",
        "generation_time"
    ]
    
    methods = df['method'].unique()
    if len(methods) != 2:
        print(f"Warning: Expected 2 methods (GraphRAG vs RAG), found: {methods}")
    
    print("\n" + "="*50)
    print("📊 PHARMAREC EXPERIMENT ANALYSIS FOR PAPER")
    print("="*50)
    print(f"Total Cases: {len(df) // len(methods)}")
    print(f"Methods: {', '.join(methods)}\n")

    # 1. Descriptive Statistics Table
    stats_df = df.groupby("method")[metrics].agg(['mean', 'std']).round(4)
    print("### 1. Descriptive Statistics (Mean ± Std Dev)")
    print(stats_df.to_markdown())
    print("\n")

    # 2. Comparative Analysis (Win Rate & T-Tests)
    comparison_results = []
    
    # Determine which method is which (assuming RAG vs GraphRAG usually)
    # We want to compare Method B vs Method A.
    method_a = "RAG"
    method_b = "GraphRAG"
    
    if method_a not in methods or method_b not in methods:
        method_a, method_b = methods[0], methods[1]

    print(f"### 2. Comparative Analysis: {method_b} vs {method_a}")
    
    df_a = df[df['method'] == method_a].set_index('case_id')
    df_b = df[df['method'] == method_b].set_index('case_id')
    
    # Align dataframes
    common_cases = df_a.index.intersection(df_b.index)
    df_a = df_a.loc[common_cases]
    df_b = df_b.loc[common_cases]
    
    for metric in metrics:
        # Paired T-Test (assuming normal distribution, but good enough for N>30)
        # or Wilcoxon Signed-Rank Test for robustness
        
        diff = df_b[metric] - df_a[metric]
        
        # Win/Tie/Loss
        wins = (diff > 0).sum()
        ties = (diff == 0).sum()
        losses = (diff < 0).sum()
        
        # T-Test
        try:
            t_stat, p_val = stats.ttest_rel(df_b[metric], df_a[metric])
            significance = "*" if p_val < 0.05 else "ns"
            if p_val < 0.01: significance = "**"
            if p_val < 0.001: significance = "***"
        except Exception:
            t_stat, p_val, significance = 0, 1.0, "error"
            
        comparison_results.append({
            "Metric": metric,
            f"{method_b} Mean": df_b[metric].mean(),
            f"{method_a} Mean": df_a[metric].mean(),
            "Diff (%)": ((df_b[metric].mean() - df_a[metric].mean()) / df_a[metric].mean() * 100) if df_a[metric].mean() != 0 else 0,
            "Wins/Ties/Losses": f"{wins}/{ties}/{losses}",
            "P-Value": f"{p_val:.4f} ({significance})"
        })
        
    comp_df = pd.DataFrame(comparison_results)
    print(comp_df.to_markdown(index=False, floatfmt=".4f"))
    
    print("\n")
    print("Legend: * p<0.05, ** p<0.01, *** p<0.001 (Paired T-Test)")
    print("Note: 'Wins' means GraphRAG score > RAG score.")

    # 3. Latex Output for Paper
    print("\n### 3. LaTeX Table Export")
    latex_table = comp_df[['Metric', f'{method_b} Mean', f'{method_a} Mean', 'P-Value']].to_latex(index=False, float_format="%.3f")
    print(latex_table)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", type=str, default="results/graph_vs_rag_v2_results.csv", help="Path to results CSV")
    args = parser.parse_args()
    
    analyze_results(args.file)
