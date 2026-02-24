import csv
import sys

csv_path = sys.argv[1] if len(sys.argv) > 1 else "results/google-gemini-3-flash-preview/graph_vs_rag_v2_results.csv"

rows = list(csv.DictReader(open(csv_path, "r", encoding="utf-8")))

rag = {r["case_id"]: float(r["medical_accuracy_score"]) for r in rows if r["method"] == "RAG"}
graph = {r["case_id"]: float(r["medical_accuracy_score"]) for r in rows if r["method"] == "GraphRAG"}
graph_ctx = {r["case_id"]: r["retrieved_context"][:150] for r in rows if r["method"] == "GraphRAG"}

print(f"{'Case':<14} {'RAG':>8} {'Graph':>8} {'Delta':>8} {'Winner':>8}")
print("-" * 54)

total_r = total_g = 0
wins_r = wins_g = 0
losses = []

for c in sorted(rag.keys()):
    r_acc = rag[c]
    g_acc = graph[c]
    delta = g_acc - r_acc
    winner = "Graph" if g_acc > r_acc else "RAG"
    total_r += r_acc
    total_g += g_acc
    if g_acc > r_acc:
        wins_g += 1
    else:
        wins_r += 1
        losses.append((c, r_acc, g_acc, delta, graph_ctx[c]))
    print(f"{c:<14} {r_acc:>8.3f} {g_acc:>8.3f} {delta:>+8.3f} {winner:>8}")

n = len(rag)
print("-" * 54)
print(f"{'MEAN':<14} {total_r/n:>8.3f} {total_g/n:>8.3f} {(total_g-total_r)/n:>+8.3f}")
print(f"Wins: RAG={wins_r}, GraphRAG={wins_g}")

print(f"\n=== GraphRAG LOSSES ({len(losses)} cases) ===")
for c, r_acc, g_acc, delta, ctx in sorted(losses, key=lambda x: x[3]):
    print(f"\n{c}: RAG={r_acc:.3f} Graph={g_acc:.3f} (delta={delta:+.3f})")
    print(f"  Context: {ctx}...")
