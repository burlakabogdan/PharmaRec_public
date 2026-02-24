import json
import os
import sys


def main() -> int:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    try:
        from src.core.config import get_settings
        from fastapi.testclient import TestClient
        from src.main import app
    except Exception as e:
        print(f"[fail] import error: {e}")
        return 2

    settings = get_settings()
    if not settings.OPENAI_API_KEY:
        print("[fail] OPENAI_API_KEY is not configured; cannot test pgvector mode")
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

    cond_debug = (
        data.get("query_normalized", {})
        .get("retrieval_debug", {})
        .get("conditions", [{}])[0]
    )
    mode = cond_debug.get("mode")
    matched_targets = cond_debug.get("matched_targets") or []

    if mode != "pgvector":
        print(f"[fail] expected mode=pgvector, got mode={mode}")
        return 1

    if len(matched_targets) == 0:
        print("[fail] expected matched_targets non-empty for pgvector mode")
        return 1

    print("[ok] retrieval mode is pgvector")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
