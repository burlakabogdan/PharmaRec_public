"""Diagnose why 9 GraphRAG cases have empty retrieval context."""
import json
import psycopg2
from dotenv import load_dotenv
import os
from openai import OpenAI

load_dotenv()
conn = psycopg2.connect(os.getenv("DATABASE_URL"))
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

EMPTY_CASES = [
    "CASE_EN_05", "CASE_EN_10", "CASE_EN_20", "CASE_EN_22",
    "CASE_EN_24", "CASE_EN_25", "CASE_EN_27", "CASE_EN_29", "CASE_EN_30"
]

with open("data/7_qa_dataset.json", "r", encoding="utf-8") as f:
    all_cases = {c["id"]: c for c in json.load(f)}


def find_node(name):
    """Same logic as GraphRAGPipeline.find_node_id"""
    cur = conn.cursor()
    cur.execute("SELECT id, name, type FROM nodes WHERE name ILIKE %s", (name,))
    res = cur.fetchone()
    if res:
        return res[0], res[1], res[2], "ILIKE"
    
    text = name.replace("\n", " ").strip()
    resp = client.embeddings.create(input=[text], model="text-embedding-3-small")
    emb = resp.data[0].embedding
    cur.execute("SELECT id, name, type FROM nodes ORDER BY embedding <-> %s::vector LIMIT 1", (emb,))
    res = cur.fetchone()
    cur.close()
    if res:
        return res[0], res[1], res[2], "VECTOR"
    return None, None, None, None


def count_edges(node_id):
    cur = conn.cursor()
    cur.execute("""
        SELECT e.relation, COUNT(*) 
        FROM edges e 
        WHERE e.source_id = %s OR e.target_id = %s
        GROUP BY e.relation
        ORDER BY COUNT(*) DESC
    """, (node_id, node_id))
    rows = cur.fetchall()
    cur.close()
    return rows


def check_treats_edges(drug_id, cond_id):
    cur = conn.cursor()
    cur.execute("""
        SELECT e.relation, e.confidence_score
        FROM edges e
        WHERE e.relation = 'TREATS'
          AND e.source_id = %s AND e.target_id = %s
    """, (drug_id, cond_id))
    rows = cur.fetchall()
    cur.close()
    return rows


def check_inc_dec_edges(drug_id, lab_id):
    cur = conn.cursor()
    cur.execute("""
        SELECT e.relation, e.confidence_score
        FROM edges e
        WHERE e.relation IN ('INCREASES', 'DECREASES')
          AND ((e.source_id = %s AND e.target_id = %s)
            OR (e.source_id = %s AND e.target_id = %s))
    """, (drug_id, lab_id, lab_id, drug_id))
    rows = cur.fetchall()
    cur.close()
    return rows


for case_id in EMPTY_CASES:
    case = all_cases[case_id]
    drug_query = case.get("drug_query", "")
    conditions = case.get("conditions", [])
    labs = case.get("labs", {})
    interaction = case.get("interaction_query", "")
    
    print(f"\n{'='*60}")
    print(f"{case_id}")
    print(f"  drug_query: {drug_query}")
    print(f"  conditions: {conditions}")
    print(f"  labs: {labs}")
    print(f"  interaction: {interaction}")
    
    # Step 1: Find drug node
    if drug_query:
        d_id, d_name, d_type, d_method = find_node(drug_query)
        print(f"\n  DRUG NODE: id={d_id}, name='{d_name}', type={d_type}, match={d_method}")
        
        if d_id:
            edges = count_edges(d_id)
            print(f"  EDGES from/to drug ({len(edges)} relation types):")
            for rel, cnt in edges:
                print(f"    {rel}: {cnt}")
            
            # Step 2: Check conditions
            for cond in conditions:
                c_id, c_name, c_type, c_method = find_node(cond)
                print(f"\n  CONDITION '{cond}': id={c_id}, name='{c_name}', type={c_type}, match={c_method}")
                if c_id and d_id:
                    treats = check_treats_edges(d_id, c_id)
                    print(f"    TREATS edges drug→cond: {treats}")
            
            # Step 3: Check labs
            for lab_name, val in labs.items():
                l_id, l_name, l_type, l_method = find_node(lab_name)
                print(f"\n  LAB '{lab_name}={val}': id={l_id}, name='{l_name}', type={l_type}, match={l_method}")
                if l_id and d_id:
                    inc_dec = check_inc_dec_edges(d_id, l_id)
                    print(f"    INC/DEC edges: {inc_dec}")
    else:
        print("  NO drug_query!")

conn.close()
