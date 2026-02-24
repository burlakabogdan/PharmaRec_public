import unittest
from contextlib import contextmanager
from types import SimpleNamespace

from src.core import recommend_structured_service


class _FakeSettings:
    EMBEDDING_PROVIDER = ""
    EMBEDDING_MODEL = "text-embedding-3-small"
    OPENAI_API_KEY = ""

    PHARMAREC_RECOMMEND_DOC_SCOPE_MODE = "global"
    PHARMAREC_RECOMMEND_DOC_SCOPE_WHEN_MISSING = "global"
    PHARMAREC_RECOMMEND_HYBRID_MIN_CANDIDATES = 1
    PHARMAREC_RECOMMEND_HYBRID_MIN_TREATS_ROWS = 1


class _FakeCursor:
    def __init__(self):
        self._rows = []
        self._row = None

        self._indicator = {
            "id": 1,
            "code": "potassium",
            "name": "Potassium",
            "default_unit_id": 10,
            "loinc_code": "2823-3",
            "synonyms": ["K"],
            "description": "Serum potassium",
            "critical_low": 2.5,
            "critical_high": 6.5,
            "created_at": "2025-01-01T00:00:00Z",
        }
        self._unit = {"id": 10, "name": "mmol/L", "symbol": "mmol/L", "ucum_code": "mmol/L"}
        self._rr = {
            "id": 100,
            "indicator_id": 1,
            "category": "ADULT",
            "sex": "BOTH",
            "age_min_years": 18,
            "age_max_years": None,
            "min": 3.5,
            "max": 5.1,
            "source": "unit-test",
        }

    def execute(self, query, params=None):
        q = " ".join(str(query).split())
        params = tuple(params) if params is not None else None

        # doc scope validation
        if "FROM documents" in q and "id = ANY" in q:
            self._rows = []
            self._row = None
            return

        if "FROM documents" in q and "SELECT 1 AS ok" in q:
            self._row = {"ok": 1}
            self._rows = []
            return

        # BiomarkerRegistry: resolve indicator and reference range/unit
        if "FROM lab_indicators" in q and "WHERE loinc_code = %s" in q:
            loinc = params[0] if params else None
            self._row = self._indicator if loinc == "2823-3" else None
            self._rows = []
            return

        if "FROM lab_units" in q and "WHERE id = %s" in q:
            self._row = self._unit
            self._rows = []
            return

        if "FROM lab_indicator_reference_ranges" in q and "WHERE indicator_id = %s" in q:
            self._rows = [self._rr]
            self._row = None
            return

        # Retrieval: TREATS (global ilike path)
        if "FROM edges e" in q and "WHERE e.relation = 'TREATS'" in q:
            self._rows = [
                {
                    "source": "DrugA",
                    "relation": "TREATS",
                    "target": "Any",
                    "confidence_score": 1.0,
                    "doc_id": None,
                    "quote": "treats",
                },
                {
                    "source": "DrugB",
                    "relation": "TREATS",
                    "target": "Any",
                    "confidence_score": 1.0,
                    "doc_id": None,
                    "quote": "treats",
                },
            ]
            self._row = None
            return

        # Contraindications: return none
        if "FROM edges e" in q and "WHERE e.relation = 'CONTRAINDICATED_WITH'" in q:
            self._rows = []
            self._row = None
            return

        if "FROM quarantine" in q and "relation = 'CONTRAINDICATED_WITH'" in q:
            self._rows = []
            self._row = None
            return

        # Gating evidence: INCREASES/DECREASES
        if "WHERE e.relation IN ('INCREASES', 'DECREASES')" in q:
            drug = params[0] if params else None
            if drug == "DrugA":
                self._rows = [
                    {
                        "source": "DrugA",
                        "relation": "INCREASES",
                        "target": "Potassium",
                        "confidence_score": 0.9,
                        "doc_id": None,
                        "quote": "increases potassium",
                    }
                ]
            else:
                self._rows = [
                    {
                        "source": "DrugB",
                        "relation": "DECREASES",
                        "target": "Potassium",
                        "confidence_score": 0.9,
                        "doc_id": None,
                        "quote": "decreases potassium",
                    }
                ]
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


class TestRecommendStructuredLabGating(unittest.TestCase):
    def test_labs_high_potassium_penalizes_increases_boosts_decreases(self):
        req = SimpleNamespace(
            doc_id=None,
            doc_ids=None,
            conditions=["Anything"],
            labs={"LOINC:2823-3": {"value": 6.0, "unit": "mmol/L"}},
            constraints={},
            top_k=5,
        )

        out = recommend_structured_service.recommend_structured(
            req,
            get_db_cursor=_fake_get_db_cursor,
            get_settings=lambda: _FakeSettings(),
            normalize_candidate_drugs_evidence=lambda x: x,
            try_insert_execution_log=lambda **_: None,
            logger=__import__("logging").getLogger("test"),
        )

        self.assertIn("query_normalized", out)
        self.assertIn("candidate_drugs", out)
        qn = out["query_normalized"]
        self.assertEqual(len(qn.get("labs_evaluated") or []), 1)
        self.assertEqual((qn.get("labs_evaluated") or [])[0].get("classification"), "HIGH")

        drugs = out["candidate_drugs"]
        self.assertEqual(len(drugs), 2)
        self.assertEqual(drugs[0]["drug"], "DrugB")
        self.assertIn("lab_gating", drugs[0])
        self.assertGreater(float(drugs[0]["lab_gating"]["delta"]), 0.0)

        self.assertEqual(drugs[1]["drug"], "DrugA")
        self.assertIn("lab_gating", drugs[1])
        self.assertLess(float(drugs[1]["lab_gating"]["delta"]), 0.0)

    def test_legacy_labs_format_key_number_is_accepted(self):
        req = SimpleNamespace(
            doc_id=None,
            doc_ids=None,
            conditions=["Anything"],
            labs={"LOINC:2823-3": 6.0},
            constraints={},
            top_k=5,
        )

        out = recommend_structured_service.recommend_structured(
            req,
            get_db_cursor=_fake_get_db_cursor,
            get_settings=lambda: _FakeSettings(),
            normalize_candidate_drugs_evidence=lambda x: x,
            try_insert_execution_log=lambda **_: None,
            logger=__import__("logging").getLogger("test"),
        )

        qn = out["query_normalized"]
        self.assertNotIn("invalid_lab_format", qn.get("warnings") or [])
        self.assertEqual(len(qn.get("labs_evaluated") or []), 1)
        self.assertEqual((qn.get("labs_evaluated") or [])[0].get("classification"), "HIGH")


if __name__ == "__main__":
    unittest.main()
