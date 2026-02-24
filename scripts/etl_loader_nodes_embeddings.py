import json
import os
import time
import psycopg2
from psycopg2.extras import Json
from openai import OpenAI
from dotenv import load_dotenv

# --- settings --- 
load_dotenv()
DB_DSN = os.getenv("DATABASE_URL")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

if not DB_DSN or not OPENAI_API_KEY:
    raise ValueError("check DB_DSN and OPENAI_API_KEY in .env")

client = OpenAI(api_key=OPENAI_API_KEY)

# Global cache for node IDs: {"Ibuprofen": 123}
NODE_ID_MAP = {}

def get_db_connection():
    return psycopg2.connect(DB_DSN)

def generate_embedding(text):
    """Generates vector through OpenAI (text-embedding-3-small)"""
    try:
        text = text.replace("\n", " ").strip()
        response = client.embeddings.create(
            input=[text],
            model="text-embedding-3-small"
        )
        return response.data[0].embedding
    except Exception as e:
        print(f"❌ Error generating vector for '{text}': {e}")
        return None

def prefetch_nodes(conn):
    """
    FIX: Loads ALL existing nodes from the database into memory at the start.
    It guarantees that we find ID even of nodes that were created before.
    """
    print("\n📥 Synchronizing nodes from DB...")
    with conn.cursor() as cur:
        cur.execute("SELECT name, id FROM nodes")
        rows = cur.fetchall()
        for name, node_id in rows:
            NODE_ID_MAP[name] = node_id
    
    print(f"   ✅ Loaded {len(NODE_ID_MAP)} existing nodes into memory.")

def build_doc_uuid_map(conn):
    print("\n🗺️  Building Document ID map...")
    mapping = {}
    
    # 1. Читаємо JSON
    if not os.path.exists("data/1_source_docs.json"):
        print("❌ Файл data/1_source_docs.json не знайдено!")
        return {}

    with open("data/1_source_docs.json", 'r', encoding='utf-8') as f:
        json_docs = json.load(f)
    
    id_to_title = {}
    for doc in json_docs:
        doc_ref_id = doc.get("doc_id") or doc.get("id")
        if not doc_ref_id:
            print("   ⚠️ Warning: source doc missing 'doc_id'/'id' field; skipping")
            continue
        id_to_title[doc_ref_id] = doc.get("title")
    
    # 2. Читаємо Базу
    with conn.cursor() as cur:
        cur.execute("SELECT title, id FROM documents")
        db_docs = cur.fetchall() 
        
    title_to_uuid = {row[0]: str(row[1]) for row in db_docs}

    # 3. Merging
    for doc_ref_id, title in id_to_title.items():
        if title in title_to_uuid:
            mapping[doc_ref_id] = title_to_uuid[title]
        else:
            print(f"   ⚠️ Warning: Document '{title}' not found in DB!")
            
    print(f"   📎 Found {len(mapping)} matches.")
    return mapping

def load_nodes(conn):
    print("\n🕸️  Checking and loading new Nodes...")
    if not os.path.exists("data/5_graph_nodes.json"):
        print("❌ File data/5_graph_nodes.json not found!")
        return

    with open("data/5_graph_nodes.json", 'r', encoding='utf-8') as f:
        data = json.load(f)
        nodes = data.get("nodes", [])

    with conn.cursor() as cur:
        for node in nodes:
            name = node['name']
            node_type = node['type']
            
            # If node already exists in the map (from prefetch), skip it
            if name in NODE_ID_MAP:
                # print(f"   ⏩ {name} вже існує")
                continue

            # Generate vector for NEW node
            print(f"   ✨ Creating new node: {name}")
            embedding = generate_embedding(name)
            if not embedding:
                continue

            cur.execute("""
                INSERT INTO nodes (name, type, embedding)
                VALUES (%s, %s, %s)
                RETURNING id
            """, (name, node_type, embedding))
            
            real_id = cur.fetchone()[0]
            NODE_ID_MAP[name] = real_id
            
            time.sleep(0.05) 
            
    conn.commit()

def load_edges(conn, doc_map):
    print("\n🔗  Loading Edges...")
    if not os.path.exists("data/6_graph_edges.json"):
        print("❌ File data/6_graph_edges.json not found!")
        return

    with open("data/6_graph_edges.json", 'r', encoding='utf-8') as f:
        data = json.load(f)
        edges = data.get("edges", [])

    success_count = 0
    with conn.cursor() as cur:
        for edge in edges:
            src_name = edge['source']
            tgt_name = edge['target']
            doc_ref = edge.get('doc_id')
            
            # Get ID from global map
            src_id = NODE_ID_MAP.get(src_name)
            tgt_id = NODE_ID_MAP.get(tgt_name)
            real_doc_uuid = doc_map.get(doc_ref)

            # Error diagnosis
            if not src_id:
                print(f"   ❌ Error: No ID for source node '{src_name}'")
                continue
            if not tgt_id:
                print(f"   ❌ Error: No ID for target node '{tgt_name}'")
                continue
            if not real_doc_uuid:
                print(f"   ⚠️ Warning: Document '{doc_ref}' not found (edge will be without source)")
                # Can continue, passing None, or skip. Skip for cleanliness.
                continue

            # Check for duplicate edge (to avoid duplicates on re-run)
            cur.execute("""
                SELECT id FROM edges 
                WHERE source_id = %s AND target_id = %s AND relation = %s
            """, (src_id, tgt_id, edge['relation']))
            
            if cur.fetchone():
                # print(f"   ⏩ Edge exists: {src_name} -> {tgt_name}")
                continue

            # Insert edge
            cur.execute("""
                INSERT INTO edges (
                    source_id, target_id, relation, 
                    confidence_score, source_doc_id, model_used, properties
                )
                VALUES (%s, %s, %s, %s, %s, 'manual_etl', %s)
            """, (
                src_id, tgt_id, edge['relation'], 
                edge['confidence'], real_doc_uuid, 
                Json(edge.get('properties', {}))
            ))
            print(f"   ✅ Edge: {src_name} --[{edge['relation']}]--> {tgt_name}")
            success_count += 1

    conn.commit()
    print(f"\n✨ Successfully added {success_count} new edges.")

def main():
    try:
        conn = get_db_connection()
        print("✅ Connected to DB.")
        
        # 1. At first we load all existing nodes from the database (Fix)
        prefetch_nodes(conn)
        
        # 2. Add new nodes if they don't exist
        load_nodes(conn)
        
        # 3. Build document map
        doc_map = build_doc_uuid_map(conn)
        
        # 4. Load edges
        load_edges(conn, doc_map)
        
        print("\n🎉 Graph successfully built!")
        
    except Exception as e:
        print(f"\n❌ Critical error: {e}")
    finally:
        if conn: conn.close()

if __name__ == "__main__":
    main()