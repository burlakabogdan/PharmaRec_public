import unittest
from contextlib import contextmanager

from src.core.biomarker_registry import BiomarkerRegistry


class _FakeCursor:
    def __init__(self):
        self.executed = []
        self._rows = []
        self._row = None

        self._indicators_by_loinc = {
            "2823-3": {
                "id": 1,
                "code": "potassium",
                "name": "Potassium",
                "default_unit_id": 10,
                "loinc_code": "2823-3",
                "synonyms": ["K", "Serum potassium"],
                "description": "Serum potassium (K+)",
                "critical_low": 2.5,
                "critical_high": 6.5,
                "created_at": "2025-01-01T00:00:00Z",
            }
        }
        self._indicators_by_code = {
            "potassium": self._indicators_by_loinc["2823-3"],
        }
        self._units = {
            10: {"id": 10, "name": "mmol/L", "symbol": "mmol/L", "ucum_code": "mmol/L"},
        }
        self._ranges_by_indicator_id = {
            1: [
                {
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
            ]
        }

    def execute(self, query, params=None):
        q = " ".join(str(query).split())
        self.executed.append((q, tuple(params) if params is not None else None))

        if "FROM lab_indicators" in q and "WHERE loinc_code = %s" in q:
            loinc = (params or [None])[0]
            self._row = self._indicators_by_loinc.get(loinc)
            self._rows = []
            return

        if "FROM lab_indicators" in q and "WHERE code = %s" in q:
            code = (params or [None])[0]
            self._row = self._indicators_by_code.get(code)
            self._rows = []
            return

        if "FROM lab_indicators" in q and "code ILIKE %s" in q:
            like = (params or [None])[0] or ""
            needle = like.strip("%").lower()
            results = []
            for ind in self._indicators_by_loinc.values():
                if needle in ind["code"].lower() or needle in ind["name"].lower():
                    results.append(ind)
                    continue
                for s in ind.get("synonyms") or []:
                    if needle in str(s).lower():
                        results.append(ind)
                        break
            self._rows = results
            self._row = None
            return

        if "FROM lab_units" in q and "WHERE id = %s" in q:
            unit_id = (params or [None])[0]
            self._row = self._units.get(int(unit_id)) if unit_id is not None else None
            self._rows = []
            return

        if "FROM lab_indicator_reference_ranges" in q and "WHERE indicator_id = %s" in q:
            indicator_id = (params or [None])[0]
            self._rows = list(self._ranges_by_indicator_id.get(int(indicator_id), [])) if indicator_id is not None else []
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


class TestBiomarkerRegistryRuntime(unittest.TestCase):
    def test_search_by_loinc_prefix(self):
        reg = BiomarkerRegistry(get_db_cursor=_fake_get_db_cursor)
        rows = reg.search("LOINC:2823-3")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["code"], "potassium")

    def test_search_by_lab_prefix(self):
        reg = BiomarkerRegistry(get_db_cursor=_fake_get_db_cursor)
        rows = reg.search("LAB:potassium")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["loinc_code"], "2823-3")

    def test_search_generic_matches_synonyms(self):
        reg = BiomarkerRegistry(get_db_cursor=_fake_get_db_cursor)
        rows = reg.search("serum potassium")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["code"], "potassium")

    def test_evaluate_unknown_indicator(self):
        reg = BiomarkerRegistry(get_db_cursor=_fake_get_db_cursor)
        out = reg.evaluate("LOINC:0000-0", 1.0, "mmol/L")
        self.assertIsNone(out["indicator"])
        self.assertEqual(out["warnings"], ["unknown_indicator"])

    def test_evaluate_unsupported_unit(self):
        reg = BiomarkerRegistry(get_db_cursor=_fake_get_db_cursor)
        out = reg.evaluate("LOINC:2823-3", 5.0, "mg/dL")
        self.assertIsNotNone(out["indicator"])
        self.assertIn("unsupported_unit", out["warnings"])
        self.assertIsNone(out["classification"])

    def test_evaluate_classification_high_and_not_critical(self):
        reg = BiomarkerRegistry(get_db_cursor=_fake_get_db_cursor)
        out = reg.evaluate("LOINC:2823-3", 6.0, "mmol/L", {"category": "ADULT", "sex": "BOTH", "age_years": 40})
        self.assertEqual(out["classification"], "HIGH")
        self.assertFalse(out["is_critical"])  # critical_high is 6.5

    def test_evaluate_critical_high(self):
        reg = BiomarkerRegistry(get_db_cursor=_fake_get_db_cursor)
        out = reg.evaluate("LOINC:2823-3", 7.0, "mmol/L", {"category": "ADULT", "sex": "BOTH", "age_years": 40})
        self.assertEqual(out["classification"], "HIGH")
        self.assertTrue(out["is_critical"])  # critical_high is 6.5


if __name__ == "__main__":
    unittest.main()
