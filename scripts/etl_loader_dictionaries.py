import json
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()
DB_DSN = os.getenv("DATABASE_URL")

def get_db_connection():
    return psycopg2.connect(DB_DSN)

def load_lab_units(cur, unit_name):
    """
    Helper function: Creates or finds the ID of a unit of measurement.
    """
    if not unit_name:
        return None
        
    # Try to find
    cur.execute("SELECT id FROM lab_units WHERE name = %s", (unit_name,))
    res = cur.fetchone()
    if res:
        return res[0]
        
    # If not found, create it
    print(f"   📏 Creating Unit: {unit_name}")
    cur.execute("INSERT INTO lab_units (name) VALUES (%s) RETURNING id", (unit_name,))
    return cur.fetchone()[0]

def process_labs(conn):
    print("\n🧪 Processing Lab Indicators & Ranges...")
    file_path = "data/3_dictionary_labs.json"
    
    if not os.path.exists(file_path):
        print(f"⚠️ File not found: {file_path}")
        return

    with open(file_path, 'r', encoding='utf-8') as f:
        labs = json.load(f)

    with conn.cursor() as cur:
        for item in labs:
            # 1. Unit (Foreign Key)
            unit_name = item.get('unit')
            unit_id = load_lab_units(cur, unit_name)
            
            # 2. Indicator
            # Use ON CONFLICT to avoid duplicates on re-run
            cur.execute("""
                INSERT INTO lab_indicators (
                    code, name, synonyms, default_unit_id, 
                    critical_low, critical_high, loinc_code
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (code) DO UPDATE SET
                    name = EXCLUDED.name,
                    critical_low = EXCLUDED.critical_low,
                    critical_high = EXCLUDED.critical_high
                RETURNING id
            """, (
                item['code'], 
                item['name'], 
                item.get('synonyms', []), 
                unit_id,
                item.get('critical_low'),
                item.get('critical_high'),
                item.get('loinc_code')
            ))
            
            indicator_id = cur.fetchone()[0]
            print(f"   ✅ Indicator: {item['name']} (ID: {indicator_id})")
            
            # 3. Reference Ranges
            # Clear old ranges for this indicator (to avoid duplicates on re-run)
            cur.execute("DELETE FROM lab_indicator_reference_ranges WHERE indicator_id = %s", (indicator_id,))
            
            ranges = item.get('ranges', [])
            for r in ranges:
                cur.execute("""
                    INSERT INTO lab_indicator_reference_ranges (
                        indicator_id, category, sex, min, max, age_min_years, age_max_years
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                """, (
                    indicator_id,
                    r.get('category', 'ADULT'),
                    r.get('sex', 'BOTH'),
                    r.get('min'),
                    r.get('max'),
                    r.get('age_min'),
                    r.get('age_max')  
                ))
            print(f"      Added {len(ranges)} ranges")
            
    conn.commit()

def process_drugs(conn):
    print("\n💊 Processing Drugs...")
    file_path = "data/2_dictionary_drugs.json"
    
    if not os.path.exists(file_path):
        print(f"⚠️ File not found: {file_path}")
        return

    with open(file_path, 'r', encoding='utf-8') as f:
        drugs = json.load(f)

    with conn.cursor() as cur:
        for d in drugs:
            cur.execute("""
                INSERT INTO drugs (name, synonyms)
                VALUES (%s, %s)
                ON CONFLICT (name) DO UPDATE SET
                    synonyms = EXCLUDED.synonyms
            """, (d['canonical_name'], d['synonyms']))
            print(f"   ✅ Drug: {d['canonical_name']}")
    conn.commit()

def process_diseases(conn):
    print("\n🦠 Processing Diseases...")
    file_path = "data/4_dictionary_diseases.json"
    
    if not os.path.exists(file_path):
        print(f"⚠️ File not found: {file_path}")
        return

    with open(file_path, 'r', encoding='utf-8') as f:
        diseases = json.load(f)

    with conn.cursor() as cur:
        for dis in diseases:
            cur.execute("""
                INSERT INTO diseases (name, icd10_code)
                VALUES (%s, %s)
                ON CONFLICT (name) DO UPDATE SET
                    icd10_code = EXCLUDED.icd10_code
            """, (dis['name'], dis.get('icd10')))
            print(f"   ✅ Disease: {dis['name']}")
    conn.commit()

def main():
    try:
        conn = get_db_connection()
        print("🔗 Connected to DB.")
        
        # Order is important!
        process_labs(conn)      # fill units, indicators, ranges
        process_drugs(conn)     # fill drugs
        process_diseases(conn)  # fill diseases
        
        print("\n🎉 Dictionaries populated successfully!")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
    finally:
        if conn: conn.close()

if __name__ == "__main__":
    main()