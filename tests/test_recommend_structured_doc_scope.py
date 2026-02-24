import unittest
from contextlib import contextmanager
from unittest.mock import patch

from fastapi.testclient import TestClient


class _FakeSettings:
    EMBEDDING_PROVIDER = "openai"
    EMBEDDING_MODEL = "text-embedding-3-small"
    OPENAI_API_KEY = ""

    PHARMAREC_RECOMMEND_DOC_SCOPE_MODE = "hybrid"
    PHARMAREC_RECOMMEND_DOC_SCOPE_WHEN_MISSING = "global"
    PHARMAREC_RECOMMEND_HYBRID_MIN_CANDIDATES = 1
    PHARMAREC_RECOMMEND_HYBRID_MIN_TREATS_ROWS = 1


class _FakeCursor:
    def __init__(self):
        self._rows = []
        self._row = None

    def execute(self, query, params=None):
        q = " ".join(str(query).split())

        if "FROM documents" in q and "id = ANY" in q:
            ids = []
            if params and len(params) >= 1 and params[0]:
                ids = list(params[0])
            self._rows = [{"id": str(i)} for i in ids]
            self._row = None
            return

        if "FROM documents" in q and "SELECT 1 AS ok" in q:
            self._row = {"ok": 1}
            self._rows = []
            return

        if "FROM edges e" in q and "WHERE e.relation = 'TREATS'" in q:
            doc_id = "c5ec60d9-47ec-4cd8-91aa-ac828552ac72"
            self._rows = [
                {
                    "source": "Metformin",
                    "relation": "TREATS",
                    "target": "Type 2 Diabetes Mellitus",
                    "confidence_score": 0.95,
                    "doc_id": doc_id,
                    "quote": "Metformin is considered the first-line therapy for type 2 diabetes mellitus",
                }
            ]
            self._row = None
            return

        if "FROM edges e" in q and "WHERE e.relation = 'CONTRAINDICATED_WITH'" in q:
            doc_id = "c5ec60d9-47ec-4cd8-91aa-ac828552ac72"
            self._rows = [
                {
                    "source": "Metformin",
                    "relation": "CONTRAINDICATED_WITH",
                    "target": "Severe renal impairment",
                    "confidence_score": 0.05,
                    "doc_id": doc_id,
                    "quote": "contraindicated when eGFR is below 30 mL/min/1.73 m2",
                }
            ]
            self._row = None
            return

        if "FROM quarantine" in q:
            self._rows = []
            self._row = None
            return

        self._rows = []
        self._row = None

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._row


@contextmanager
def _fake_get_db_cursor(commit=False):
    yield _FakeCursor()


class TestRecommendStructuredDocScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from src.main import app

        cls.client = TestClient(app)

    def test_doc_ids_single_sets_query_normalized_doc_id(self):
        payload = {
            "doc_ids": ["c5ec60d9-47ec-4cd8-91aa-ac828552ac72"],
            "conditions": ["Type 2 Diabetes"],
            "labs": {},
            "constraints": {},
            "top_k": 5,
        }

        with patch("src.api.routes.get_settings", return_value=_FakeSettings()), patch(
            "src.api.routes.get_db_cursor", _fake_get_db_cursor
        ), patch("src.api.routes._try_insert_execution_log", lambda **kwargs: None):
            resp = self.client.post("/api/v1/recommend_structured", json=payload)

        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["query_normalized"]["doc_ids"], ["c5ec60d9-47ec-4cd8-91aa-ac828552ac72"])
        self.assertEqual(data["query_normalized"]["doc_id"], "c5ec60d9-47ec-4cd8-91aa-ac828552ac72")
        self.assertEqual(data["query_normalized"]["retrieval_debug"]["doc_scope_mode"], "hybrid")

    def test_doc_id_single_alias_behaves_like_doc_ids(self):
        payload = {
            "doc_id": "c5ec60d9-47ec-4cd8-91aa-ac828552ac72",
            "conditions": ["Type 2 Diabetes"],
            "labs": {},
            "constraints": {},
            "top_k": 5,
        }

        with patch("src.api.routes.get_settings", return_value=_FakeSettings()), patch(
            "src.api.routes.get_db_cursor", _fake_get_db_cursor
        ), patch("src.api.routes._try_insert_execution_log", lambda **kwargs: None):
            resp = self.client.post("/api/v1/recommend_structured", json=payload)

        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["query_normalized"]["doc_ids"], ["c5ec60d9-47ec-4cd8-91aa-ac828552ac72"])
        self.assertEqual(data["query_normalized"]["doc_id"], "c5ec60d9-47ec-4cd8-91aa-ac828552ac72")
        self.assertEqual(data["query_normalized"]["retrieval_debug"]["doc_scope_mode"], "hybrid")

    def test_invalid_doc_id_rejected(self):
        payload = {"doc_id": "string", "conditions": ["Type 2 Diabetes"], "top_k": 5}

        resp = self.client.post("/api/v1/recommend_structured", json=payload)
        self.assertEqual(resp.status_code, 422)


if __name__ == "__main__":
    unittest.main()
