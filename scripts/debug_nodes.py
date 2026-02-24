import json
import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()
DB_DSN = os.getenv("DATABASE_URL")

def check_system():
    conn = psycopg2.connect(DB_DSN)
    cur = conn.cursor()
    
    # 1. Що в базі?
    cur.execute("SELECT count(*) FROM nodes")
    count_db = cur.fetchone()[0]
    print(f"📊 Вузлів у базі даних: {count_db}")
    
    if count_db > 0:
        cur.execute("SELECT name FROM nodes LIMIT 5")
        print(f"   Приклади: {[r[0] for r in cur.fetchall()]}")
    
    # 2. Що у файлі?
    if os.path.exists("data/5_graph_nodes.json"):
        with open("data/5_graph_nodes.json", 'r', encoding='utf-8') as f:
            data = json.load(f)
            # Перевірка структури
            if isinstance(data, list):
                print("❌ ПОМИЛКА JSON: Файл містить список [...], а треба об'єкт {'nodes': [...]}")
                nodes = data
            else:
                nodes = data.get("nodes", [])
                print(f"📂 Вузлів у JSON файлі: {len(nodes)}")
                
            # Перевірка конкретного вузла
            found = any(n['name'] == 'Spironolactone' for n in nodes)
            print(f"   Spironolactone у файлі: {'✅ Є' if found else '❌ НЕМАЄ'}")
    else:
        print("❌ Файл data/5_graph_nodes.json не знайдено")

    conn.close()

if __name__ == "__main__":
    check_system()