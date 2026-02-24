import argparse
import os
import sys
import uuid

import logging


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test: insert a fake ingestion result into DB")
    parser.add_argument("--doc-id", help="Optional UUID for document id")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    try:
        from src.core.ingest_persistence import save_results_to_db
        from src.core.config import get_settings
        from src.database.connection import get_db_cursor
    except Exception as e:
        print(f"[fail] import error: {e}")
        return 2

    logger = logging.getLogger(__name__)

    doc_id = args.doc_id or str(uuid.uuid4())
    text = "Metformin is first-line therapy for type 2 diabetes and reduces HbA1c."

    results = {
        "model_used": "smoke-test",
        "valid_facts": [
            {
                "source": "Metformin",
                "relation": "TREATS",
                "target": "Type 2 Diabetes Mellitus",
                "context": "",
                "original_quote": "Metformin is considered the first-line therapy for type 2 diabetes mellitus",
                "confidence_score": 0.95,
                "reason": "smoke",
            },
            {
                "source": "Metformin",
                "relation": "DECREASES",
                "target": "HbA1c levels",
                "context": "",
                "original_quote": "has been shown to significantly reduce HbA1c levels",
                "confidence_score": 0.85,
                "reason": "smoke",
            },
        ],
        "quarantine_facts": [
            {
                "source": "Metformin",
                "relation": "CONTRAINDICATED_WITH",
                "target": "Severe renal impairment",
                "context": "GFR < 30",
                "original_quote": "contraindicated when eGFR is below 30 mL/min/1.73 m2",
                "confidence_score": 0.05,
                "reason": "smoke",
            }
        ],
    }

    try:
        save_results_to_db(
            doc_id=doc_id,
            results=results,
            text=text,
            get_db_cursor=get_db_cursor,
            get_settings=get_settings,
            logger=logger,
        )
        print(f"[ok] inserted doc_id={doc_id}")

        with get_db_cursor(commit=False) as cur:
            cur.execute("SELECT COUNT(*) AS c FROM documents")
            documents_total = cur.fetchone()["c"]

            cur.execute("SELECT COUNT(*) AS c FROM nodes")
            nodes_total = cur.fetchone()["c"]

            cur.execute("SELECT COUNT(*) AS c FROM nodes WHERE embedding IS NOT NULL")
            nodes_with_embedding = cur.fetchone()["c"]

            cur.execute("SELECT COUNT(*) AS c FROM edges")
            edges_total = cur.fetchone()["c"]

            cur.execute("SELECT COUNT(*) AS c FROM quarantine")
            quarantine_total = cur.fetchone()["c"]

            cur.execute("SELECT COUNT(*) AS c FROM edges WHERE source_doc_id = %s", (doc_id,))
            edges_for_doc = cur.fetchone()["c"]

            cur.execute("SELECT COUNT(*) AS c FROM quarantine WHERE source_doc_id = %s", (doc_id,))
            quarantine_for_doc = cur.fetchone()["c"]

        print("[ok] totals:")
        print(f"- documents:  {documents_total}")
        print(f"- nodes:      {nodes_total}")
        print(f"- nodes_emb:  {nodes_with_embedding}")
        print(f"- edges:      {edges_total} (for doc: {edges_for_doc})")
        print(f"- quarantine: {quarantine_total} (for doc: {quarantine_for_doc})")

        return 0

    except Exception as e:
        print(f"[fail] ingest smoke failed: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
