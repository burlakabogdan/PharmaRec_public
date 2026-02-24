"""Check DB schema for nodes, edges, documents tables."""
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()
conn = psycopg2.connect(os.getenv("DATABASE_URL"))
cur = conn.cursor()

for table in ["nodes", "edges", "documents"]:
    cur.execute(
        "SELECT column_name, data_type FROM information_schema.columns WHERE table_name=%s ORDER BY ordinal_position",
        (table,),
    )
    print(f"\n=== {table} ===")
    for r in cur.fetchall():
        print(f"  {r[0]:30s} {r[1]}")

# Check if edges have source_document_id or similar link
print("\n=== Sample edges with properties ===")
cur.execute("SELECT source_id, relation, target_id, properties FROM edges WHERE properties != '{}' LIMIT 5")
for r in cur.fetchall():
    print(f"  {r}")

# Check if nodes have document_id link
print("\n=== Sample nodes ===")
cur.execute("SELECT id, name, type FROM nodes LIMIT 5")
for r in cur.fetchall():
    print(f"  {r}")

# Check documents linked to Gidazepam
print("\n=== Documents matching 'Гідазепам' or 'Gidazepam' ===")
cur.execute("SELECT id, title FROM documents WHERE title ILIKE '%%Гідазепам%%' OR title ILIKE '%%Gidazepam%%' OR content_raw ILIKE '%%Гідазепам%%'")
for r in cur.fetchall():
    print(f"  {r}")

conn.close()
