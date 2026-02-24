import json
import os
import sys


def main() -> int:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    os.environ["OPENAI_API_KEY"] = ""

    try:
        from fastapi.testclient import TestClient
        from src.main import app
    except Exception as e:
        print(f"[fail] import error: {e}")
        return 2

    client = TestClient(app)

    payload = {
        "conditions": ["Type 2 Diabetes"],
        "labs": {"hba1c": 9.2, "egfr": 25},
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

    mode = (
        data.get("query_normalized", {})
        .get("retrieval_debug", {})
        .get("conditions", [{}])[0]
        .get("mode")
    )

    if mode != "ilike":
        print(f"[fail] expected mode=ilike, got mode={mode}")
        return 1

    print("[ok] retrieval mode is ilike")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
