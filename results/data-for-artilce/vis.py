import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Налаштування стилю для Q1 публікації
sns.set_theme(style="whitegrid")
plt.rcParams.update({'font.size': 14, 'font.family': 'serif'})

# --- ДАНІ ДЛЯ ГРАФІКА 1 (Категорії) ---
categories_data = {
    'Category': [
        'DIRECT_EXTRACTION', 'HARD_NEGATIVE', 'CONDITIONAL_LOGIC', 
        'MULTI_HOP_REASONING', 'SIDE_EFFECTS', 'MONITORING', 'RISK', 'INTERACTIONS'
    ],
    'AGENTIC': [0.6133, 0.5500, 0.8000, 0.5719, 1.0000, 0.9000, 0.0000, 0.2000],
    'BASELINE': [0.7000, 0.0500, 0.2000, 0.6333, 1.0000, 0.9333, 0.0000, 0.2000]
}
df_cat = pd.melt(pd.DataFrame(categories_data), id_vars=['Category'], var_name='Method', value_name='F1 Score')

# --- ДАНІ ДЛЯ ГРАФІКА 2 (Моделі: F1 vs Cost) ---
# Дані взяті з вашої таблиці (mean F1 та cost_per_case)
models_data = {
    'Model': ['GPT-5-Mini', 'GPT-5.2-Pro', 'Gemini-3-Flash', 'Gemini-3-Pro', 'LLaMA-3.3-70B'],
    'F1_Ag': [0.5948, 0.6587, 0.7560, 0.5060, 0.4722],
    'Cost_Ag': [0.0058, 0.2219, 0.0051, 0.0288, 0.0041],
    'F1_Bs': [0.5000, 0.5417, 0.4861, 0.3750, 0.3056],
    'Cost_Bs': [0.0029, 0.0863, 0.0030, 0.0109, 0.0019]
}
df_models = pd.DataFrame(models_data)

# --- ГРАФІК 1: BAR CHART ---
fig1, ax1 = plt.subplots(figsize=(12, 6))
sns.barplot(data=df_cat, x='F1 Score', y='Category', hue='Method', palette='muted', ax=ax1)
ax1.set_title('A. Mean F1 Score by Knowledge Category', loc='left', fontweight='bold')
ax1.set_xlim(0, 1.1)
ax1.legend(title='Method', frameon=True)
fig1.tight_layout()
fig1.savefig('fig1_categories.png', dpi=300)
plt.show()

# --- ГРАФІК 2: GROUPED BAR CHART (F1 по моделям) ---
df_f1_long = pd.melt(
    df_models[['Model', 'F1_Ag', 'F1_Bs']].rename(columns={'F1_Ag': 'Agentic', 'F1_Bs': 'Baseline'}),
    id_vars=['Model'], var_name='Method', value_name='F1 Score',
)
fig2, ax2 = plt.subplots(figsize=(10, 6))
bars = sns.barplot(
    data=df_f1_long, x='Model', y='F1 Score', hue='Method',
    palette={'Agentic': '#4C72B0', 'Baseline': '#DD8452'}, ax=ax2,
)
# Анотації значень на стовпчиках
for container in ax2.containers:
    ax2.bar_label(container, fmt='%.2f', fontsize=10, padding=3)
ax2.set_ylim(0, 1.0)
ax2.set_title('B. Mean F1 Score by LLM Provider', loc='left', fontweight='bold')
ax2.set_xlabel('LLM Provider')
ax2.set_ylabel('Mean F1 Score')
ax2.legend(title='Method', frameon=True)
fig2.tight_layout()
fig2.savefig('fig2_cost_efficiency.png', dpi=300)
plt.show()

# --- ДАНІ ДЛЯ ГРАФІКА 3 (F1 Heatmap: Provider × Category, AGENTIC only) ---
heatmap_data = pd.DataFrame({
    'DIRECT_EXTRACTION': [0.7333, 0.6667, 0.7500, 0.5833, 0.3333],
    'HARD_NEGATIVE':     [0.5000, 0.5000, 0.7500, 0.5000, 0.5000],
    'CONDITIONAL_LOGIC': [1.0000, 1.0000, 1.0000, 0.5000, 0.5000],
    'MULTI_HOP_REASONING': [0.5857, 0.5357, 0.7857, 0.4524, 0.5000],
    'SIDE_EFFECTS':      [1.0000, 1.0000, 1.0000, 1.0000, 1.0000],
    'MONITORING':        [0.5000, 1.0000, 1.0000, 1.0000, 1.0000],
    'RISK':              [0.0000, 0.0000, 0.0000, 0.0000, 0.0000],
    'INTERACTIONS':      [0.0000, 0.5000, 0.5000, 0.0000, 0.0000],
}, index=['GPT-5-Mini', 'GPT-5.2-Pro', 'Gemini-3-Flash', 'Gemini-3-Pro', 'LLaMA-3.3-70B'])

# --- ГРАФІК 3: HEATMAP ---
fig3, ax3 = plt.subplots(figsize=(14, 5))
sns.heatmap(
    heatmap_data, annot=True, fmt='.2f', cmap='YlOrRd',
    vmin=0, vmax=1, linewidths=0.5, linecolor='white',
    cbar_kws={'label': 'Mean F1 Score'}, ax=ax3,
)
ax3.set_title('C. F1 Score Heatmap — Provider × Category (Agentic)', loc='left', fontweight='bold')
ax3.set_xlabel('Knowledge Category')
ax3.set_ylabel('LLM Provider')
ax3.set_xticklabels(ax3.get_xticklabels(), rotation=35, ha='right')
fig3.tight_layout()
fig3.savefig('fig3_heatmap.png', dpi=300)
plt.show()