from __future__ import annotations

from typing import Any, Callable, Optional


class BiomarkerRegistry:
    def __init__(self, *, get_db_cursor: Callable[..., Any]):
        self._get_db_cursor = get_db_cursor

    def search(self, query: str, *, limit: int = 20) -> list[dict]:
        q = (query or "").strip()
        if not q:
            return []

        prefix = q.split(":", 1)[0].upper() if ":" in q else ""
        if prefix == "LOINC":
            loinc = q.split(":", 1)[1].strip()
            with self._get_db_cursor(commit=False) as cur:
                cur.execute(
                    """
                    SELECT id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high, created_at
                    FROM lab_indicators
                    WHERE loinc_code = %s
                    """,
                    (loinc,),
                )
                row = cur.fetchone()
                return [row] if row else []

        if prefix == "LAB":
            code = q.split(":", 1)[1].strip()
            with self._get_db_cursor(commit=False) as cur:
                cur.execute(
                    """
                    SELECT id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high, created_at
                    FROM lab_indicators
                    WHERE code = %s
                    """,
                    (code,),
                )
                row = cur.fetchone()
                return [row] if row else []

        like = f"%{q}%"
        with self._get_db_cursor(commit=False) as cur:
            cur.execute(
                """
                SELECT id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high, created_at
                FROM lab_indicators
                WHERE code ILIKE %s
                   OR name ILIKE %s
                   OR loinc_code = %s
                   OR EXISTS (
                        SELECT 1
                        FROM unnest(COALESCE(synonyms, ARRAY[]::text[])) s
                        WHERE s ILIKE %s
                   )
                ORDER BY id
                LIMIT %s
                """,
                (like, like, q, like, int(limit or 20)),
            )
            return list(cur.fetchall() or [])

    def evaluate(
        self,
        key: str,
        value: float,
        unit: Optional[str] = None,
        context: Optional[dict] = None,
    ) -> dict:
        warnings: list[str] = []

        indicator = self._resolve_indicator(key)
        if not indicator:
            return {
                "key": key,
                "value": value,
                "unit": unit,
                "indicator": None,
                "reference_range": None,
                "classification": None,
                "is_critical": False,
                "warnings": ["unknown_indicator"],
            }

        expected_unit = self._resolve_expected_unit(default_unit_id=indicator.get("default_unit_id"))
        if unit and expected_unit:
            expected_values = [
                str(expected_unit.get("ucum_code") or ""),
                str(expected_unit.get("symbol") or ""),
            ]
            if not any(u and u.strip().lower() == unit.strip().lower() for u in expected_values):
                warnings.append("unsupported_unit")
                return {
                    "key": key,
                    "value": value,
                    "unit": unit,
                    "indicator": indicator,
                    "reference_range": None,
                    "classification": None,
                    "is_critical": False,
                    "warnings": warnings,
                }

        ranges = self._list_reference_ranges(indicator_id=int(indicator["id"]))
        selected = self._select_reference_range(ranges=ranges, context=context)
        if not selected:
            warnings.append("no_reference_range")
            return {
                "key": key,
                "value": value,
                "unit": unit,
                "indicator": indicator,
                "reference_range": None,
                "classification": None,
                "is_critical": self._is_critical(indicator=indicator, value=value),
                "warnings": warnings,
            }

        classification = self._classify(value=value, rr=selected)
        return {
            "key": key,
            "value": value,
            "unit": unit,
            "indicator": indicator,
            "reference_range": selected,
            "classification": classification,
            "is_critical": self._is_critical(indicator=indicator, value=value),
            "warnings": warnings,
        }

    def _resolve_indicator(self, key: str) -> Optional[dict]:
        k = (key or "").strip()
        if not k:
            return None

        prefix = k.split(":", 1)[0].upper() if ":" in k else ""
        if prefix == "LOINC":
            loinc = k.split(":", 1)[1].strip()
            with self._get_db_cursor(commit=False) as cur:
                cur.execute(
                    """
                    SELECT id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high, created_at
                    FROM lab_indicators
                    WHERE loinc_code = %s
                    """,
                    (loinc,),
                )
                return cur.fetchone()

        if prefix == "LAB":
            code = k.split(":", 1)[1].strip()
            with self._get_db_cursor(commit=False) as cur:
                cur.execute(
                    """
                    SELECT id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high, created_at
                    FROM lab_indicators
                    WHERE code = %s
                    """,
                    (code,),
                )
                return cur.fetchone()

        results = self.search(k, limit=1)
        return results[0] if results else None

    def _resolve_expected_unit(self, *, default_unit_id: Any) -> Optional[dict]:
        if not default_unit_id:
            return None
        with self._get_db_cursor(commit=False) as cur:
            cur.execute(
                "SELECT id, name, symbol, ucum_code FROM lab_units WHERE id = %s",
                (default_unit_id,),
            )
            return cur.fetchone()

    def _list_reference_ranges(self, *, indicator_id: int) -> list[dict]:
        with self._get_db_cursor(commit=False) as cur:
            cur.execute(
                """
                SELECT id, indicator_id, category, sex, age_min_years, age_max_years, min, max, source
                FROM lab_indicator_reference_ranges
                WHERE indicator_id = %s
                ORDER BY id
                """,
                (indicator_id,),
            )
            return list(cur.fetchall() or [])

    def _select_reference_range(self, *, ranges: list[dict], context: Optional[dict]) -> Optional[dict]:
        if not ranges:
            return None

        ctx = context or {}
        category = (ctx.get("category") or "ADULT").upper() if isinstance(ctx.get("category"), str) else "ADULT"
        sex = (ctx.get("sex") or "BOTH").upper() if isinstance(ctx.get("sex"), str) else "BOTH"
        age_years = ctx.get("age_years")

        def _matches(rr: dict) -> bool:
            if category and str(rr.get("category") or "").upper() != category:
                return False
            rr_sex = str(rr.get("sex") or "").upper()
            if rr_sex and rr_sex not in (sex, "BOTH"):
                return False
            if age_years is None:
                return True
            amin = rr.get("age_min_years")
            amax = rr.get("age_max_years")
            if amin is not None and float(age_years) < float(amin):
                return False
            if amax is not None and float(age_years) > float(amax):
                return False
            return True

        candidates = [rr for rr in ranges if _matches(rr)]
        if not candidates:
            return None

        def _rank(rr: dict) -> tuple:
            rr_sex = str(rr.get("sex") or "").upper()
            sex_rank = 0 if rr_sex == sex else 1
            amin = rr.get("age_min_years")
            amax = rr.get("age_max_years")
            open_ended_rank = 0 if (amin is None and amax is None) else 1
            return (sex_rank, open_ended_rank, int(rr.get("id") or 0))

        return sorted(candidates, key=_rank)[0]

    def _classify(self, *, value: float, rr: dict) -> Optional[str]:
        rmin = rr.get("min")
        rmax = rr.get("max")
        if rmin is None and rmax is None:
            return None
        if rmin is not None and float(value) < float(rmin):
            return "LOW"
        if rmax is not None and float(value) > float(rmax):
            return "HIGH"
        return "NORMAL"

    def _is_critical(self, *, indicator: dict, value: float) -> bool:
        cl = indicator.get("critical_low")
        ch = indicator.get("critical_high")
        if cl is not None and float(value) < float(cl):
            return True
        if ch is not None and float(value) > float(ch):
            return True
        return False
