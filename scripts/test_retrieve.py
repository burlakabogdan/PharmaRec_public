"""Quick test of GraphRAG retrieve after changes."""
import os
import sys
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, ".")

from src.evaluation.run_exp_graph_vs_rag import GraphRAGPipeline

DB_DSN = os.getenv("DATABASE_URL")
g = GraphRAGPipeline(DB_DSN, provider_string="openai:gpt-4o-mini")

# CASE_UA_05: Gidazepam + Alcohol (was the weakest case)
print("=== CASE_UA_05 (Gidazepam + Alcohol) ===")
facts = g.retrieve("Чи можна випити пива під час прийому Гідазепаму?", [], {}, "Gidazepam", "Alcohol")
for f in facts:
    print(f"  {f[:200]}")

print(f"\n  Total facts: {len(facts)}")

# CASE_UA_01: Spironolactone + Hyperkalemia (regression check)
print("\n=== CASE_UA_01 (Spironolactone + Hyperkalemia) ===")
facts2 = g.retrieve("У пацієнта калій 6.2. Чи можна призначити Спіронолактон?", ["Hyperkalemia"], {"Potassium, Serum": 6.2}, "Spironolactone", None)
for f in facts2:
    print(f"  {f[:200]}")

print(f"\n  Total facts: {len(facts2)}")

g.conn.close()
