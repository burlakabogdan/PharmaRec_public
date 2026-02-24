import logging
import unittest
from contextlib import contextmanager
from unittest.mock import patch

from src.core.ingest_service import ingest_text
from src.models.schemas import IngestRequest


class _FakeCursor:
    def __init__(self):
        self._row = None
        self._rows = []
        self.executed = []

        self._documents_by_source_id = {}
        self._article_rows_by_source_id = {}

    def seed_article(self, *, source_id: int, title: str, article_text: str):
        self._article_rows_by_source_id[int(source_id)] = {
            "source_id": int(source_id),
            "source_type": "article",
            "title": title,
            "text": article_text,
        }

    def execute(self, query, params=None):
        q = " ".join(str(query).split())
        self.executed.append((q, tuple(params) if params is not None else None))

        if "SELECT id::text AS id FROM documents WHERE source_id = %s" in q:
            source_id = int((params or [0])[0])
            doc_id = self._documents_by_source_id.get(source_id)
            self._row = {"id": doc_id} if doc_id else None
            self._rows = []
            return

        if "JOIN sources_articles" in q and "WHERE s.id = %s" in q and "s.source_type = 'article'" in q:
            source_id = int((params or [0])[0])
            self._row = self._article_rows_by_source_id.get(source_id)
            self._rows = []
            return

        self._row = None
        self._rows = []

    def fetchone(self):
        return self._row

    def fetchall(self):
        return list(self._rows)


class _FakeGraph:
    def __init__(self):
        self.invocations = []

    def invoke(self, inputs):
        self.invocations.append(dict(inputs))
        return {"model_used": "unit", "valid_facts": [], "quarantine_facts": []}


class TestIngestSourceArticleUnit(unittest.TestCase):
    def test_ingest_article_ignores_request_text_and_is_idempotent(self):
        logger = logging.getLogger("test")

        cursor = _FakeCursor()
        cursor.seed_article(
            source_id=123,
            title="Article title",
            article_text="ARTICLE TEXT SHOULD WIN",
        )

        @contextmanager
        def fake_get_db_cursor(commit=False):
            yield cursor

        graph = _FakeGraph()

        saved_calls = []

        def fake_save_results_to_db(*, doc_id, results, text, title=None, source_id=None, **kwargs):
            saved_calls.append(
                {
                    "doc_id": doc_id,
                    "results": results,
                    "text": text,
                    "title": title,
                    "source_id": source_id,
                }
            )
            # emulate upsert behavior: link source_id -> doc_id for future idempotency check
            if source_id is not None:
                cursor._documents_by_source_id[int(source_id)] = str(doc_id)

        request = IngestRequest.model_validate(
            {
                "text": "REQUEST TEXT MUST BE IGNORED",
                "source": {"type": "article", "id": 123},
                "metadata": {"title": "ignored"},
                "model_override": "openai",
            }
        )

        with patch("src.core.ingest_service.core_save_results_to_db", side_effect=fake_save_results_to_db):
            out1 = ingest_text(
                request=request,
                graph=graph,
                get_db_cursor=fake_get_db_cursor,
                get_settings=lambda: object(),
                logger=logger,
                try_insert_execution_log=None,
            )
            out2 = ingest_text(
                request=request,
                graph=graph,
                get_db_cursor=fake_get_db_cursor,
                get_settings=lambda: object(),
                logger=logger,
                try_insert_execution_log=None,
            )

        self.assertEqual(out1["status"], "success")
        self.assertEqual(out2["status"], "success")
        self.assertEqual(out1["doc_id"], out2["doc_id"], "doc_id must be idempotent for same source")

        self.assertGreaterEqual(len(graph.invocations), 2)
        self.assertEqual(graph.invocations[0]["text"], "ARTICLE TEXT SHOULD WIN")
        self.assertEqual(graph.invocations[1]["text"], "ARTICLE TEXT SHOULD WIN")

        self.assertGreaterEqual(len(saved_calls), 2)
        self.assertEqual(saved_calls[0]["text"], "ARTICLE TEXT SHOULD WIN")
        self.assertEqual(saved_calls[0]["title"], "Article title")
        self.assertEqual(saved_calls[0]["source_id"], 123)


if __name__ == "__main__":
    unittest.main()
