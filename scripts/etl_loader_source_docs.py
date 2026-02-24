import json
import os
import psycopg2
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
DB_DSN = os.getenv("DATABASE_URL")

if not DB_DSN:
    raise ValueError("❌ Error: DB_DSN is not specified in .env")

def get_db_connection():
    return psycopg2.connect(DB_DSN)

def load_source_docs():
    file_path = "data/1_source_docs.json"
    
    if not os.path.exists(file_path):
        print(f"❌ File not found: {file_path}")
        return

    print(f"📂 Opening {file_path}...")
    
    with open(file_path, 'r', encoding='utf-8') as f:
        docs = json.load(f)

    conn = get_db_connection()
    
    try:
        with conn.cursor() as cur:
            for doc in docs:
                doc_ref_id = doc.get('doc_id')
                title = doc.get('title')
                text = doc.get('text')

                print(f"Processing: {doc_ref_id} - {title}")

                # 1. Create record in SOURCES table
                # This registers new data ingestion
                cur.execute("""
                    INSERT INTO sources (source_type) 
                    VALUES ('raw_text') 
                    RETURNING id
                """)
                source_id = cur.fetchone()[0]

                # 2. Save "raw" text in SOURCES_RAW_TEXTS (Archive)
                # Here we store the original unchanged text
                cur.execute("""
                    INSERT INTO sources_raw_texts (source_id, title, text, ingested)
                    VALUES (%s, %s, %s, true)
                """, (source_id, title, text))

                # 3. Create working record in DOCUMENTS
                # This UUID is needed for the graph!
                cur.execute("""
                    INSERT INTO documents (title, content_raw, source_id)
                    VALUES (%s, %s, %s)
                    RETURNING id
                """, (title, text, source_id))
                
                real_uuid = cur.fetchone()[0]

                print(f"   ✅ Saved! Source ID: {source_id} -> Document UUID: {real_uuid}")
                print(f"   💡 Important: In the next scripts '{doc_ref_id}' will be replaced with '{real_uuid}'")
                print("-" * 50)

        conn.commit()
        print("\n🎉 All documents successfully loaded into the database!")

    except Exception as e:
        conn.rollback()
        print(f"\n❌ Critical error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    load_source_docs()