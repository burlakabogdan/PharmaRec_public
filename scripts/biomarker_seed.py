import argparse
import os
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed Biomarker Registry: 5 lab indicators + reference ranges")
    parser.add_argument("--dry-run", action="store_true", help="Print SQL that would be executed, but do not modify DB")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    try:
        from psycopg2.extras import execute_values
        from src.database.connection import get_db_cursor
    except Exception as e:
        print(f"[fail] import error: {e}")
        return 2

    units = [
        {"name": "millimole per liter", "symbol": "mmol/L", "ucum_code": "mmol/L"},
        {"name": "milligram per deciliter", "symbol": "mg/dL", "ucum_code": "mg/dL"},
        {"name": "percent", "symbol": "%", "ucum_code": "%"},
        {"name": "mL/min/1.73 m2", "symbol": "mL/min/1.73 m2", "ucum_code": "mL/min/1.73m2"},
    ]

    # Minimal MVP dataset (adult ranges, approximate values). Adjust later as needed.
    indicators = [
        {
            "code": "potassium",
            "name": "Potassium",
            "loinc_code": "2823-3",
            "default_unit_ucum": "mmol/L",
            "synonyms": ["K", "Serum potassium"],
            "description": "Serum potassium (K+)",
            "critical_low": 2.5,
            "critical_high": 6.5,
            "ranges": [
                {"category": "ADULT", "sex": "BOTH", "age_min_years": 18, "age_max_years": None, "min": 3.5, "max": 5.1, "source": "MVP"},
            ],
        },
        {
            "code": "sodium",
            "name": "Sodium",
            "loinc_code": "2951-2",
            "default_unit_ucum": "mmol/L",
            "synonyms": ["Na", "Serum sodium"],
            "description": "Serum sodium (Na+)",
            "critical_low": 120.0,
            "critical_high": 160.0,
            "ranges": [
                {"category": "ADULT", "sex": "BOTH", "age_min_years": 18, "age_max_years": None, "min": 135.0, "max": 145.0, "source": "MVP"},
            ],
        },
        {
            "code": "creatinine",
            "name": "Creatinine",
            "loinc_code": "2160-0",
            "default_unit_ucum": "mg/dL",
            "synonyms": ["Serum creatinine", "SCr"],
            "description": "Serum creatinine",
            "critical_low": None,
            "critical_high": None,
            "ranges": [
                {"category": "ADULT", "sex": "MALE", "age_min_years": 18, "age_max_years": None, "min": 0.74, "max": 1.35, "source": "MVP"},
                {"category": "ADULT", "sex": "FEMALE", "age_min_years": 18, "age_max_years": None, "min": 0.59, "max": 1.04, "source": "MVP"},
            ],
        },
        {
            "code": "egfr",
            "name": "Estimated Glomerular Filtration Rate",
            "loinc_code": "62238-1",
            "default_unit_ucum": "mL/min/1.73m2",
            "synonyms": ["eGFR", "GFR"],
            "description": "Estimated glomerular filtration rate",
            "critical_low": None,
            "critical_high": None,
            "ranges": [
                {"category": "ADULT", "sex": "BOTH", "age_min_years": 18, "age_max_years": None, "min": 90.0, "max": None, "source": "MVP"},
            ],
        },
        {
            "code": "hba1c",
            "name": "Hemoglobin A1c",
            "loinc_code": "4548-4",
            "default_unit_ucum": "%",
            "synonyms": ["HbA1c", "A1c"],
            "description": "Hemoglobin A1c",
            "critical_low": None,
            "critical_high": None,
            "ranges": [
                {"category": "ADULT", "sex": "BOTH", "age_min_years": 18, "age_max_years": None, "min": None, "max": 5.6, "source": "MVP"},
            ],
        },
    ]

    if args.dry_run:
        print("[dry-run] would upsert indicators by loinc_code and insert reference ranges")
        print("[dry-run] would upsert lab_units by ucum_code and set default_unit_id on lab_indicators")
        for i in indicators:
            print(f"- {i['code']} LOINC:{i['loinc_code']} ranges={len(i['ranges'])}")
        return 0

    # Upsert by code (existing unique constraint) and also ensure loinc_code uniqueness.
    with get_db_cursor(commit=True) as cur:
        unit_ids: dict[str, int] = {}
        for u in units:
            ucum_code = u.get("ucum_code")
            name = u.get("name")
            symbol = u.get("symbol")

            row = None
            if ucum_code:
                cur.execute(
                    "SELECT id, ucum_code FROM lab_units WHERE ucum_code = %s",
                    (ucum_code,),
                )
                row = cur.fetchone()

            if not row and name:
                cur.execute(
                    "SELECT id, ucum_code FROM lab_units WHERE name = %s",
                    (name,),
                )
                row = cur.fetchone()

            if row:
                cur.execute(
                    """
                    UPDATE lab_units
                    SET name = %s,
                        symbol = %s,
                        ucum_code = %s
                    WHERE id = %s
                    RETURNING id, ucum_code
                    """,
                    (name, symbol, ucum_code, int(row["id"])),
                )
            else:
                cur.execute(
                    """
                    INSERT INTO lab_units (name, symbol, ucum_code)
                    VALUES (%s, %s, %s)
                    RETURNING id, ucum_code
                    """,
                    (name, symbol, ucum_code),
                )

            row2 = cur.fetchone()
            if row2 and row2.get("ucum_code") is not None:
                unit_ids[str(row2["ucum_code"])] = int(row2["id"])

        for i in indicators:
            default_unit_id = unit_ids.get(i.get("default_unit_ucum") or "")
            cur.execute(
                """
                INSERT INTO lab_indicators (
                    code,
                    name,
                    default_unit_id,
                    loinc_code,
                    synonyms,
                    description,
                    critical_low,
                    critical_high
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (code)
                DO UPDATE SET
                    name = EXCLUDED.name,
                    default_unit_id = EXCLUDED.default_unit_id,
                    loinc_code = EXCLUDED.loinc_code,
                    synonyms = EXCLUDED.synonyms,
                    description = EXCLUDED.description,
                    critical_low = EXCLUDED.critical_low,
                    critical_high = EXCLUDED.critical_high
                RETURNING id
                """,
                (
                    i["code"],
                    i["name"],
                    default_unit_id,
                    i["loinc_code"],
                    i["synonyms"],
                    i["description"],
                    i["critical_low"],
                    i["critical_high"],
                ),
            )
            row = cur.fetchone()
            indicator_id = int(row["id"])

            # Idempotency: remove old ranges for this indicator, then re-insert
            cur.execute("DELETE FROM lab_indicator_reference_ranges WHERE indicator_id = %s", (indicator_id,))

            rows = []
            for rr in i["ranges"]:
                rows.append(
                    (
                        indicator_id,
                        rr["category"],
                        rr["sex"],
                        rr.get("age_min_years"),
                        rr.get("age_max_years"),
                        rr.get("min"),
                        rr.get("max"),
                        rr.get("source"),
                    )
                )

            if rows:
                execute_values(
                    cur,
                    """
                    INSERT INTO lab_indicator_reference_ranges (
                        indicator_id, category, sex, age_min_years, age_max_years, min, max, source
                    )
                    VALUES %s
                    """,
                    rows,
                )

    print("[ok] biomarker seed applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
