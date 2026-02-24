import json
from pathlib import Path
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import numpy as np
import matplotlib.patches as mpatches

# ==========================================
# ⚙️ settings
# ==========================================
# choose your json file path
SCRIPT_DIR = Path(__file__).resolve().parent
JSON_FILE_PATH = SCRIPT_DIR.parent / 'google-gemini-3-flash-preview' / 'statistical_summary.json'

# ==========================================
# 📊 visualization script
# ==========================================

def create_publication_quality_plot(file_path):

    try:
        # 1. Load data
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        print(f"✅ File successfully loaded: {file_path}")

        # 2. Prepare data for DataFrame (n=30 cases)
        # We take the average for each case to show the distribution of difficulty
        cases = []
        rag_scores = []
        graph_scores = []

        for case_id, metrics in data['per_case'].items():
            cases.append(case_id)
            rag_scores.append(metrics['rag_mean'])
            graph_scores.append(metrics['graphrag_mean'])

        # Create DataFrame (wide format) for paired lines
        df = pd.DataFrame({
            'Case': cases,
            'Vector RAG': rag_scores,
            'GraphRAG': graph_scores
        })

        # Convert to long format for Seaborn
        df_melted = df.melt(
            id_vars=['Case'], 
            var_name='Method', 
            value_name='Medical Accuracy'
        )

        # 3. Setup style (Nature/Science style)
        sns.set_theme(style="ticks", rc={"axes.grid": True, "grid.linestyle": "--"})
        plt.figure(figsize=(10, 8))

        # 4. Build lines for paired data (in background)
        # Logic: green = improvement, red = decline or tie
        improvement_count = 0
        decline_count = 0

        for i in range(len(df)):
            y_start = df['Vector RAG'][i]
            y_end = df['GraphRAG'][i]

            if y_end > y_start:
                line_color = '#2ca02c'
                line_alpha = 0.4
                improvement_count += 1
            else:
                line_color = '#d62728'
                line_alpha = 0.3
                decline_count += 1

            plt.plot(
                [0, 1],
                [y_start, y_end],
                color=line_color,
                alpha=line_alpha,
                linewidth=1.2,
                zorder=1,
            )

        # 5. Build Box Plot on top of lines
        # palette: grey for RAG (control), blue for GraphRAG (experiment)
        ax = sns.boxplot(
            x="Method",
            y="Medical Accuracy",
            data=df_melted,
            hue="Method",
            palette={"Vector RAG": "#E0E0E0", "GraphRAG": "#4A90E2"},
            dodge=False,
            width=0.4,
            linewidth=2,
            showmeans=True,
            meanprops={
                "marker": "D",
                "markerfacecolor": "white",
                "markeredgecolor": "black",
                "markersize": 6
            },
            zorder=2,
            boxprops={"alpha": 0.8},
        )
        if ax.get_legend() is not None:
            ax.get_legend().remove()

        # 6. Add points (Strip Plot) to show real distribution
        sns.stripplot(
            x="Method", 
            y="Medical Accuracy", 
            data=df_melted,
            color="#333333",
            size=5,
            alpha=0.8,
            jitter=False,
            edgecolor="white",
            linewidth=0.5,
            zorder=3,
        )

        # 7. Add statistics from JSON
        p_val = data.get('wilcoxon_signed_rank', {}).get('p_value', 0)
        delta_mean = data.get('medical_accuracy', {}).get('delta_mean', 0)

        # Format statistics text
        stats_text = (
            f"Wilcoxon $p = {p_val:.4f}$\n"
            f"Mean $\Delta = +{delta_mean:.3f}$\n"
            f"Improvements: {improvement_count}/{len(df)}\n"
            f"Declines/Ties: {decline_count}/{len(df)}"
        )
        
        #  Add statistics text box
        props = dict(boxstyle='round', facecolor='white', alpha=0.9, edgecolor='lightgray')
        ax.text(
            0.03, 0.97, stats_text, 
            transform=ax.transAxes, 
            fontsize=11, 
            verticalalignment='top', 
            bbox=props
        )

        # 8. Legend for colored lines
        green_patch = mpatches.Patch(color='#2ca02c', label='Improvement (GraphRAG > RAG)')
        red_patch = mpatches.Patch(color='#d62728', label='Decline/Tie (GraphRAG ≤ RAG)')
        plt.legend(handles=[green_patch, red_patch], loc='lower right', fontsize=9)

        # 9. Final formatting
        plt.title('Paired Performance: Vector RAG vs GraphRAG (n=30)', fontsize=14, fontweight='bold', pad=15)
        plt.ylabel('Medical Accuracy (DeepEval Score)', fontsize=12)
        plt.xlabel('') # Remove X-axis label, labels are obvious
        plt.ylim(-0.05, 1.05)
        
        # Save
        output_filename = 'rag_vs_graphrag_colored.png'
        plt.tight_layout()
        plt.savefig(output_filename, dpi=300, bbox_inches='tight')
        print(f"✅ Graph saved as: {output_filename}")
        plt.show()

    except FileNotFoundError:
        print(f"❌ Error: File not found at '{file_path}'")
    except KeyError as e:
        print(f"❌ JSON structure error: missing key {e}")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")

if __name__ == "__main__":
    create_publication_quality_plot(JSON_FILE_PATH)