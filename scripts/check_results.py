"""Quick script to inspect experiment results CSV."""
import csv
import sys
import os
import glob

def main():
    # Find the most recent results file
    pattern = "results/*/graph_vs_rag_v2_results.csv"
    files = glob.glob(pattern)
    
    if not files:
        print("No results files found.")
        return
    
    # Use most recently modified
    path = max(files, key=os.path.getmtime)
    if len(sys.argv) > 1:
        path = sys.argv[1]
    
    print(f"Reading: {path}\n")
    
    with open(path, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    
    for r in rows:
        case_id = r.get("case_id", "?")
        pipeline = r.get("pipeline", "?")
        med_acc = r.get("medical_accuracy_score", "N/A")
        ctx_prec = r.get("context_precision_score", "N/A")
        faith = r.get("faithfulness_score", "N/A")
        ctx = r.get("retrieved_context", "")[:400]
        answer = r.get("actual_output", "")[:400]
        
        print(f"=== {case_id} | {pipeline} ===")
        print(f"  med_acc={med_acc}  ctx_prec={ctx_prec}  faith={faith}")
        print(f"  CONTEXT: {ctx}")
        print(f"  ANSWER:  {answer}")
        print()

if __name__ == "__main__":
    main()
