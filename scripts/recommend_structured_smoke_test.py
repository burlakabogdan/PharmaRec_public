import json
import os
import sys


def main() -> int:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    try:
        from fastapi.testclient import TestClient
        from src.main import app
    except Exception as e:
        print(f"[fail] import error: {e}")
        return 2

    client = TestClient(app)

    payload = {
        "conditions": ["Type 2 Diabetes"],
        "labs": {
            "LOINC:4548-4": {"value": 9.2, "unit": "%"},
            "LOINC:62238-1": {"value": 25, "unit": "mL/min/1.73m2"},
            "LOINC:2823-3": {"value": 6.0, "unit": "mmol/L"},
        },
        "constraints": {},
        "top_k": 5,
    }

    resp = client.post("/api/v1/recommend_structured", json=payload)
    print(f"[info] status={resp.status_code}")

    try:
        data = resp.json()
    except Exception:
        print(resp.text)
        return 1

    print(json.dumps(data, ensure_ascii=False, indent=2))

    if resp.status_code != 200:
        return 1

    if "candidate_drugs" not in data:
        print("[fail] missing candidate_drugs")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
