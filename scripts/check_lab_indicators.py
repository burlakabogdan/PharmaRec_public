import psycopg2
from dotenv import load_dotenv
import os

load_dotenv()
conn = psycopg2.connect(os.getenv("DATABASE_URL"))
cur = conn.cursor()

# Check for Nitric Oxide related indicators
cur.execute("""
    SELECT id, code, name, critical_low, critical_high 
    FROM lab_indicators 
    WHERE name ILIKE '%nitric%' OR name ILIKE '%nitrate%' OR name ILIKE '%nitrite%' OR code ILIKE '%NO%'
""")
rows = cur.fetchall()
print("=== Nitric Oxide indicators ===")
for r in rows:
    print(r)

# Check reference ranges for those indicators
if rows:
    for r in rows:
        cur.execute("SELECT * FROM lab_indicator_reference_ranges WHERE indicator_id = %s", (r[0],))
        refs = cur.fetchall()
        print(f"\nReference ranges for {r[2]} (id={r[0]}):")
        for ref in refs:
            print(f"  {ref}")

# Also check all lab names from the dataset
print("\n=== All lab indicators in DB ===")
cur.execute("SELECT id, code, name FROM lab_indicators ORDER BY id")
for r in cur.fetchall():
    print(r)

conn.close()
