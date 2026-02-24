import os
import sys
import uuid
import logging


def main() -> int:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    try:
        from fastapi.testclient import TestClient
        from src.main import app
        from src.models.schemas import IngestRequest
        from src.core.ingest_service import ingest_text as core_ingest_text
        from src.database.connection import get_db_cursor
        from src.core.config import get_settings
        from src.core.execution_logs import try_insert_execution_log
    except Exception as e:
        print(f"[fail] import error: {e}")
        return 2

    os.environ.setdefault("OPENAI_API_KEY", "")
    os.environ.setdefault("EMBEDDING_PROVIDER", "")

    logger = logging.getLogger(__name__)
    client = TestClient(app)
    suffix = str(uuid.uuid4())[:8]

    create_resp = client.post(
        "/api/v1/catalog/sources_articles",
        json={
            "title": f"Ingest article smoke {suffix}",
            "authors": "Smoke Author",
            "doi": f"10.9999/{suffix}",
            "journal": "Smoke Journal",
            "year": 2025,
            "pages": "1-2",
            "article_text": "Metformin treats type 2 diabetes mellitus. Use caution in renal impairment.",
            "pdf_url": None,
        },
    )
    if create_resp.status_code != 200:
        print(f"[fail] create source_article -> {create_resp.status_code} {create_resp.text}")
        return 1

    created = create_resp.json()
    source_id = int(created["source"]["id"])

    class FakeGraph:
        def invoke(self, inputs):
            if not (inputs.get("text") or "").strip():
                raise ValueError("empty text")
            return {
                "model_used": "smoke-test",
                "valid_facts": [
                    {
                        "source": "Metformin",
                        "relation": "TREATS",
                        "target": "Type 2 Diabetes Mellitus",
                        "context": "",
                        "original_quote": "Metformin treats type 2 diabetes mellitus",
                        "confidence_score": 0.95,
                        "reason": "smoke",
                    }
                ],
                "quarantine_facts": [
                    {
                        "source": "Metformin",
                        "relation": "CONTRAINDICATED_WITH",
                        "target": "Severe renal impairment",
                        "context": "",
                        "original_quote": "Use caution in renal impairment",
                        "confidence_score": 0.05,
                        "reason": "smoke",
                    }
                ],
            }

    graph = FakeGraph()

    def _try_insert_execution_log(**fields) -> None:
        try_insert_execution_log(get_db_cursor=get_db_cursor, logger=logger, **fields)

    req_payload = {
        "text": "THIS WILL BE IGNORED",
        "source": {"type": "article", "id": source_id},
        "metadata": {},
        "model_override": "openai",
    }

    r1 = core_ingest_text(
        request=IngestRequest.model_validate(req_payload),
        graph=graph,
        get_db_cursor=get_db_cursor,
        get_settings=get_settings,
        logger=logger,
        try_insert_execution_log=_try_insert_execution_log,
    )
    doc_id_1 = r1.get("doc_id")

    r2 = core_ingest_text(
        request=IngestRequest.model_validate(req_payload),
        graph=graph,
        get_db_cursor=get_db_cursor,
        get_settings=get_settings,
        logger=logger,
        try_insert_execution_log=_try_insert_execution_log,
    )
    doc_id_2 = r2.get("doc_id")

    print(f"[ok] ingest #1 doc_id={doc_id_1}")
    print(f"[ok] ingest #2 doc_id={doc_id_2}")

    if doc_id_1 != doc_id_2:
        print("[fail] doc_id is not idempotent for same article source")
        return 1

    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT id::text AS id, title, source_id, content_raw FROM documents WHERE id = %s::uuid",
            (doc_id_1,),
        )
        doc_row = cur.fetchone()
        if not doc_row:
            print("[fail] document not found after ingest")
            return 1

        cur.execute("SELECT COUNT(*) AS c FROM edges WHERE source_doc_id = %s::uuid", (doc_id_1,))
        edges_for_doc = int(cur.fetchone()["c"])

        cur.execute("SELECT COUNT(*) AS c FROM quarantine WHERE source_doc_id = %s::uuid", (doc_id_1,))
        quarantine_for_doc = int(cur.fetchone()["c"])

    print(f"[ok] documents.row: {doc_row}")
    print(f"[ok] edges_for_doc={edges_for_doc} quarantine_for_doc={quarantine_for_doc}")

    if int(doc_row.get("source_id") or 0) != source_id:
        print("[fail] documents.source_id does not match article source")
        return 1

    if (doc_row.get("content_raw") or "").strip() != (
        "Metformin treats type 2 diabetes mellitus. Use caution in renal impairment."
    ):
        print("[fail] documents.content_raw does not match sources_articles.article_text")
        return 1

    rec_resp = client.post(
        "/api/v1/recommend_structured",
        json={
            "doc_id": doc_id_1,
            "conditions": ["Type 2 Diabetes"],
            "labs": {},
            "constraints": {},
            "top_k": 5,
        },
    )
    if rec_resp.status_code != 200:
        print(f"[fail] recommend_structured -> {rec_resp.status_code} {rec_resp.text}")
        return 1

    rec = rec_resp.json()
    candidates = rec.get("candidate_drugs") or []
    if not candidates:
        print(f"[fail] recommend_structured returned no candidates: {rec}")
        return 1

    expected_ref = {"type": "article", "id": source_id}
    found_ref = False
    for c in candidates:
        for ev in (c.get("supporting_facts", []) or []) + (c.get("contraindications", []) or []):
            if isinstance(ev, dict) and ev.get("doc_id") == doc_id_1 and ev.get("source_document") == expected_ref:
                found_ref = True
        lab_gating = c.get("lab_gating") if isinstance(c, dict) else None
        if isinstance(lab_gating, dict):
            for ev in lab_gating.get("evidence", []) or []:
                if isinstance(ev, dict) and ev.get("doc_id") == doc_id_1 and ev.get("source_document") == expected_ref:
                    found_ref = True

    if not found_ref:
        print(f"[fail] expected article source_document not found in evidence for doc_id={doc_id_1}")
        return 1

    print("[ok] recommend_structured evidence includes article source_document")

    del_resp = client.delete(f"/api/v1/catalog/sources_articles/{source_id}")
    if del_resp.status_code != 200:
        print(f"[fail] delete source_article -> {del_resp.status_code} {del_resp.text}")
        return 1

    with get_db_cursor(commit=False) as cur:
        cur.execute("SELECT COUNT(*) AS c FROM documents WHERE id = %s::uuid", (doc_id_1,))
        doc_left = int(cur.fetchone()["c"])

        cur.execute("SELECT COUNT(*) AS c FROM edges WHERE source_doc_id = %s::uuid", (doc_id_1,))
        edges_left = int(cur.fetchone()["c"])

        cur.execute("SELECT COUNT(*) AS c FROM quarantine WHERE source_doc_id = %s::uuid", (doc_id_1,))
        quarantine_left = int(cur.fetchone()["c"])

        cur.execute("SELECT COUNT(*) AS c FROM execution_logs WHERE doc_id = %s::uuid", (doc_id_1,))
        logs_left = int(cur.fetchone()["c"])

    print(f"[ok] after source delete: documents={doc_left} edges={edges_left} quarantine={quarantine_left} logs={logs_left}")

    if doc_left != 0 or edges_left != 0 or quarantine_left != 0 or logs_left != 0:
        print("[fail] cascade delete did not remove all linked rows")
        return 1

    print("[ok] ingest article source smoke passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
