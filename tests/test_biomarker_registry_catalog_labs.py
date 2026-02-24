import unittest
from unittest.mock import patch

from fastapi import HTTPException

from src.core.catalog import labs
from src.models.schemas import (
    LabIndicatorCreate,
    LabIndicatorUpdate,
    LabIndicatorReferenceRangeCreate,
    LabIndicatorReferenceRangeUpdate,
)


class TestBiomarkerRegistryCatalogLabs(unittest.TestCase):
    def test_create_lab_indicator_includes_biomarker_fields(self):
        payload = LabIndicatorCreate(
            code="egfr",
            name="Estimated GFR",
            default_unit_id=123,
            loinc_code="62238-1",
            synonyms=["eGFR", "GFR"],
            description="Estimated glomerular filtration rate",
            critical_low=10.0,
            critical_high=200.0,
        )

        returned = {
            "id": 1,
            "code": "egfr",
            "name": "Estimated GFR",
            "default_unit_id": 123,
            "loinc_code": "62238-1",
            "synonyms": ["eGFR", "GFR"],
            "description": "Estimated glomerular filtration rate",
            "critical_low": 10.0,
            "critical_high": 200.0,
            "created_at": "2025-01-01T00:00:00Z",
        }

        with patch.object(labs, "execute_returning_one", return_value=returned) as exec_mock:
            row = labs.create_lab_indicator(get_db_cursor=lambda **_: None, payload=payload)

        self.assertEqual(row, returned)

        self.assertTrue(exec_mock.called)
        _, kwargs = exec_mock.call_args
        query = kwargs["query"]
        params = kwargs["params"]

        # Query should include new columns (not strict on whitespace)
        self.assertIn("INSERT INTO lab_indicators", query)
        self.assertIn("loinc_code", query)
        self.assertIn("synonyms", query)
        self.assertIn("description", query)
        self.assertIn("critical_low", query)
        self.assertIn("critical_high", query)

        # Params should include biomarker fields in correct order (as implemented)
        self.assertEqual(
            params,
            (
                "egfr",
                "Estimated GFR",
                123,
                "62238-1",
                ["eGFR", "GFR"],
                "Estimated glomerular filtration rate",
                10.0,
                200.0,
            ),
        )

    def test_update_lab_indicator_can_update_biomarker_fields(self):
        payload = LabIndicatorUpdate(loinc_code="62238-1", critical_low=12.0)

        returned = {
            "id": 7,
            "code": "egfr",
            "name": "Estimated GFR",
            "default_unit_id": 123,
            "loinc_code": "62238-1",
            "synonyms": None,
            "description": None,
            "critical_low": 12.0,
            "critical_high": None,
            "created_at": "2025-01-01T00:00:00Z",
        }

        with patch.object(labs, "execute_returning_one", return_value=returned) as exec_mock:
            row = labs.update_lab_indicator(get_db_cursor=lambda **_: None, indicator_id=7, payload=payload)

        self.assertEqual(row, returned)

        _, kwargs = exec_mock.call_args
        query = kwargs["query"]
        params = kwargs["params"]

        self.assertIn("UPDATE lab_indicators SET", query)
        self.assertIn("loinc_code = %s", query)
        self.assertIn("critical_low = %s", query)
        self.assertTrue(query.strip().endswith("WHERE id = %s RETURNING id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high, created_at"))

        # params are in the same order the fields were added during loop, then indicator_id
        self.assertEqual(params, ("62238-1", 12.0, 7))

    def test_update_lab_indicator_rejects_empty_payload(self):
        payload = LabIndicatorUpdate()
        with self.assertRaises(HTTPException) as ctx:
            labs.update_lab_indicator(get_db_cursor=lambda **_: None, indicator_id=1, payload=payload)
        self.assertEqual(ctx.exception.status_code, 400)

    def test_reference_range_create_and_list_queries(self):
        rr_payload = LabIndicatorReferenceRangeCreate(
            category="ADULT",
            sex="BOTH",
            age_min_years=18,
            age_max_years=None,
            min=60,
            max=120,
            source="unit-test",
        )

        returned_rr = {
            "id": 5,
            "indicator_id": 42,
            "category": "ADULT",
            "sex": "BOTH",
            "age_min_years": 18,
            "age_max_years": None,
            "min": 60,
            "max": 120,
            "source": "unit-test",
        }

        with patch.object(labs, "execute_returning_one", return_value=returned_rr) as exec_mock:
            row = labs.create_lab_indicator_reference_range(
                get_db_cursor=lambda **_: None,
                indicator_id=42,
                payload=rr_payload,
            )

        self.assertEqual(row, returned_rr)
        _, kwargs = exec_mock.call_args
        query = kwargs["query"]
        params = kwargs["params"]
        self.assertIn("INSERT INTO lab_indicator_reference_ranges", query)
        self.assertIn("indicator_id", query)
        self.assertIn("age_min_years", query)
        self.assertIn("age_max_years", query)
        self.assertEqual(params, (42, "ADULT", "BOTH", 18, None, 60, 120, "unit-test"))

        returned_list = [returned_rr]
        with patch.object(labs, "select_many", return_value=returned_list) as list_mock:
            rows = labs.list_lab_indicator_reference_ranges(
                get_db_cursor=lambda **_: None, indicator_id=42, limit=10, offset=0
            )

        self.assertEqual(rows, returned_list)
        _, kwargs = list_mock.call_args
        self.assertIn("FROM lab_indicator_reference_ranges", kwargs["query"])
        self.assertIn("WHERE indicator_id = %s", kwargs["query"])
        self.assertEqual(kwargs["params"], (42, 10, 0))

    def test_reference_range_update_happy_path(self):
        payload = LabIndicatorReferenceRangeUpdate(max=5.2)

        existing_rr = {
            "id": 5,
            "indicator_id": 42,
            "category": "ADULT",
            "sex": "BOTH",
            "age_min_years": 18,
            "age_max_years": None,
            "min": 3.5,
            "max": 5.1,
            "source": "unit-test",
        }

        updated_rr = {
            **existing_rr,
            "max": 5.2,
        }

        with patch.object(labs, "select_one", return_value=existing_rr) as sel_mock:
            with patch.object(labs, "execute_returning_one", return_value=updated_rr) as exec_mock:
                row = labs.update_lab_indicator_reference_range(
                    get_db_cursor=lambda **_: None,
                    indicator_id=42,
                    range_id=5,
                    payload=payload,
                )

        self.assertEqual(row, updated_rr)

        _, sel_kwargs = sel_mock.call_args
        self.assertIn("FROM lab_indicator_reference_ranges", sel_kwargs["query"])
        self.assertIn("WHERE id = %s AND indicator_id = %s", sel_kwargs["query"])
        self.assertEqual(sel_kwargs["params"], (5, 42))

        _, exec_kwargs = exec_mock.call_args
        self.assertIn("UPDATE lab_indicator_reference_ranges", exec_kwargs["query"])
        self.assertIn("max = %s", exec_kwargs["query"])
        self.assertEqual(exec_kwargs["params"], (5.2, 5, 42))

    def test_reference_range_update_rejects_empty_payload(self):
        payload = LabIndicatorReferenceRangeUpdate()
        with self.assertRaises(HTTPException) as ctx:
            labs.update_lab_indicator_reference_range(
                get_db_cursor=lambda **_: None,
                indicator_id=42,
                range_id=5,
                payload=payload,
            )
        self.assertEqual(ctx.exception.status_code, 400)

    def test_reference_range_update_404_when_missing(self):
        payload = LabIndicatorReferenceRangeUpdate(max=5.2)
        with patch.object(labs, "select_one", return_value=None):
            with self.assertRaises(HTTPException) as ctx:
                labs.update_lab_indicator_reference_range(
                    get_db_cursor=lambda **_: None,
                    indicator_id=42,
                    range_id=5,
                    payload=payload,
                )
        self.assertEqual(ctx.exception.status_code, 404)

    def test_reference_range_delete_happy_path(self):
        with patch.object(labs, "execute_returning_one", return_value={"id": 5}) as exec_mock:
            out = labs.delete_lab_indicator_reference_range(
                get_db_cursor=lambda **_: None,
                indicator_id=42,
                range_id=5,
            )

        self.assertEqual(out, {"deleted": True, "id": 5})
        _, kwargs = exec_mock.call_args
        self.assertIn("DELETE FROM lab_indicator_reference_ranges", kwargs["query"])
        self.assertIn("WHERE id = %s AND indicator_id = %s", kwargs["query"])
        self.assertEqual(kwargs["params"], (5, 42))

    def test_reference_range_delete_404_when_missing(self):
        with patch.object(labs, "execute_returning_one", return_value=None):
            with self.assertRaises(HTTPException) as ctx:
                labs.delete_lab_indicator_reference_range(
                    get_db_cursor=lambda **_: None,
                    indicator_id=42,
                    range_id=5,
                )
        self.assertEqual(ctx.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
