import requests
import json
import time

BASE_URL = "http://localhost:8000/api/v1"

def create_article(title, text):
    resp = requests.post(f"{BASE_URL}/catalog/sources_articles", json={
        "title": title,
        "article_text": text
    })
    resp.raise_for_status()
    return resp.json()

def create_raw_text(title, text):
    resp = requests.post(f"{BASE_URL}/catalog/sources_raw_texts", json={
        "title": title,
        "text": text
    })
    resp.raise_for_status()
    return resp.json()

def main():
    print("Creating test sources...")
    a1 = create_article("Test Article 1", "Aspirin is used to treat pain and fever.")
    r1 = create_raw_text("Test Raw Text 1", "Paracetamol is also known as acetaminophen.")
    
    print(f"Created Article ID: {a1['source']['id']}, Ingested: {a1.get('ingested')}")
    print(f"Created Raw Text ID: {r1['source']['id']}, Ingested: {r1.get('ingested')}")
    
    print("\nTriggering batch ingestion...")
    start_time = time.time()
    batch_resp = requests.post(f"{BASE_URL}/admin/ingest-pending")
    batch_resp.raise_for_status()
    results = batch_resp.json()
    duration = time.time() - start_time
    
    print(f"Batch ingestion completed in {duration:.2f}s")
    print(json.dumps(results, indent=2))
    
    print("\nVerifying ingestion status...")
    a1_status = requests.get(f"{BASE_URL}/catalog/sources_articles/{a1['source']['id']}").json()
    r1_status = requests.get(f"{BASE_URL}/catalog/sources_raw_texts/{r1['source']['id']}").json()
    
    print(f"Article 1 Ingested: {a1_status.get('ingested')}")
    print(f"Raw Text 1 Ingested: {r1_status.get('ingested')}")
    
    if a1_status.get('ingested') and r1_status.get('ingested'):
        print("\nSUCCESS: All pending sources were ingested.")
    else:
        print("\nFAILURE: Some sources were not ingested.")

if __name__ == "__main__":
    main()
