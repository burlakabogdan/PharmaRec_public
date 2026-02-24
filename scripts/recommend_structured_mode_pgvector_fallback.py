import json
import os
import sys


def _get_embedding_literal(text: str, model: str, api_key: str) -> str:
    import litellm

    os.environ["OPENAI_API_KEY"] = api_key

    resp = litellm.embedding(model=model, input=[text])
    data = resp.get("data") if isinstance(resp, dict) else getattr(resp, "data", None)
    if not data:
        raise RuntimeError("litellm.embedding returned no data")

    emb = data[0].get("embedding") if isinstance(data[0], dict) else getattr(data[0], "embedding", None)
    if not emb:
        raise RuntimeError("litellm.embedding returned empty embedding")

    return "[" + ",".join(f"{float(x):.6f}" for x in emb) + "]"


def main() -> int:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    try:
        from fastapi.testclient import TestClient
        from src.main import app
        from src.core.config import get_settings
        from src.database.connection import get_db_cursor
    except Exception as e:
        print(f"[fail] import error: {e}")
        return 2

    settings = get_settings()
    if not settings.OPENAI_API_KEY:
        print("[fail] OPENAI_API_KEY is not configured; cannot test pgvector+ilike_fallback mode")
        return 2

    condition = "__pgvector_fallback_test__"
    prefix = "__pgvector_fallback_test_node__"

    emb_literal = _get_embedding_literal(condition, settings.EMBEDDING_MODEL, settings.OPENAI_API_KEY)

    inserted_names: list[str] = []

    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                "DELETE FROM nodes WHERE type = 'Target' AND name LIKE %s",
                (f"{prefix}%",),
            )

            for i in range(25):
                name = f"{prefix}{i:02d}"
                inserted_names.append(name)
                cur.execute(
                    """
                    INSERT INTO nodes (name, type, embedding)
                    VALUES (%s, 'Target', %s::vector)
                    ON CONFLICT (name, type) DO UPDATE SET embedding = EXCLUDED.embedding
                    """,
                    (name, emb_literal),
                )

        client = TestClient(app)

        payload = {
            "conditions": [condition],
            "labs": {},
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

        if mode != "pgvector+ilike_fallback":
            print(f"[fail] expected mode=pgvector+ilike_fallback, got mode={mode}")
            return 1

        print("[ok] retrieval mode is pgvector+ilike_fallback")
        return 0

    finally:
        try:
            with get_db_cursor(commit=True) as cur:
                cur.execute(
                    "DELETE FROM nodes WHERE type = 'Target' AND name LIKE %s",
                    (f"{prefix}%",),
                )
        except Exception as e:
            print(f"[warn] cleanup failed: {e}")


if __name__ == "__main__":
    raise SystemExit(main())
