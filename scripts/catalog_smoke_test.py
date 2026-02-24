import argparse
import os
import sys
import uuid


def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test: CRUD for catalog reference tables via FastAPI TestClient")
    parser.add_argument("--keep", action="store_true", help="Do not delete created rows")
    args = parser.parse_args()

    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)

    try:
        from fastapi.testclient import TestClient
        from src.main import app
        from src.database.connection import get_db_cursor
    except Exception as e:
        print(f"[fail] import error: {e}")
        return 2

    client = TestClient(app)
    suffix = str(uuid.uuid4())[:8]

    created_ids: dict[str, list[int]] = {
        "drugs": [],
        "lab_units": [],
        "lab_indicators": [],
        "diseases": [],
        "sources_articles": [],
        "sources_raw_texts": [],
    }

    def _check(resp, expected: int):
        if resp.status_code != expected:
            print(f"[fail] {resp.request.method} {resp.request.url} -> {resp.status_code} {resp.text}")
            raise SystemExit(1)
        return resp.json() if resp.text else None

    print("[step] drugs: create")
    drug = _check(
        client.post(
            "/api/v1/catalog/drugs",
            json={"name": f"Metformin-{suffix}", "synonyms": ["Glucophage"]},
        ),
        200,
    )
    created_ids["drugs"].append(int(drug["id"]))

    print("[step] drugs: get/list/update")
    _check(client.get(f"/api/v1/catalog/drugs/{drug['id']}"), 200)
    _check(client.get("/api/v1/catalog/drugs?limit=10&offset=0"), 200)
    updated = _check(
        client.put(
            f"/api/v1/catalog/drugs/{drug['id']}",
            json={"synonyms": ["Glucophage", "Metformin"]},
        ),
        200,
    )
    if updated.get("synonyms") != ["Glucophage", "Metformin"]:
        print(f"[fail] drug update mismatch: {updated}")
        return 1

    print("[step] lab_units: create")
    unit = _check(
        client.post(
            "/api/v1/catalog/lab_units",
            json={"name": f"milligram per deciliter-{suffix}", "symbol": "mg/dL", "ucum_code": f"mg/dL-{suffix}"},
        ),
        200,
    )
    created_ids["lab_units"].append(int(unit["id"]))

    print("[step] lab_indicators: create (FK to unit)")
    indicator = _check(
        client.post(
            "/api/v1/catalog/lab_indicators",
            json={
                "code": f"egfr_{suffix}",
                "name": f"eGFR {suffix}",
                "default_unit_id": unit["id"],
                "loinc_code": f"00000-{suffix}",
                "synonyms": ["estimated GFR", "glomerular filtration rate"],
                "description": "Smoke test indicator",
                "critical_low": 10.0,
                "critical_high": 200.0,
            },
        ),
        200,
    )
    created_ids["lab_indicators"].append(int(indicator["id"]))

    print("[step] lab_indicators: create reference range")
    rr = _check(
        client.post(
            f"/api/v1/catalog/lab_indicators/{indicator['id']}/reference_ranges",
            json={
                "category": "ADULT",
                "sex": "BOTH",
                "age_min_years": 18,
                "age_max_years": None,
                "min": 60,
                "max": 120,
                "source": "smoke",
            },
        ),
        200,
    )
    if rr.get("indicator_id") != indicator.get("id"):
        print(f"[fail] reference range indicator_id mismatch: {rr}")
        return 1

    print("[step] lab_indicators: list reference ranges")
    rr_list = _check(
        client.get(f"/api/v1/catalog/lab_indicators/{indicator['id']}/reference_ranges?limit=10&offset=0"),
        200,
    )
    if not rr_list or rr_list[0].get("id") != rr.get("id"):
        print(f"[fail] reference range list mismatch: {rr_list}")
        return 1

    print("[step] diseases: create")
    disease = _check(
        client.post(
            "/api/v1/catalog/diseases",
            json={"name": f"Type 2 diabetes mellitus-{suffix}", "icd10_code": "E11"},
        ),
        200,
    )
    created_ids["diseases"].append(int(disease["id"]))

    print("[step] sources_raw_texts: validation (missing text should 422)")
    bad = client.post(
        "/api/v1/catalog/sources_raw_texts",
        json={"title": f"Clinical note {suffix}"},
    )
    if bad.status_code != 422:
        print(f"[fail] expected 422, got {bad.status_code}: {bad.text}")
        return 1

    print("[step] sources_articles: create")
    article = _check(
        client.post(
            "/api/v1/catalog/sources_articles",
            json={
                "title": f"Metformin review {suffix}",
                "authors": "Doe J; Smith A",
                "doi": f"10.1234/{suffix}",
                "journal": "Test Journal",
                "year": 2025,
                "pages": "1-2",
                "article_text": "Metformin is first-line therapy.",
                "pdf_url": "https://example.com/article.pdf",
            },
        ),
        200,
    )
    created_ids["sources_articles"].append(int(article["source"]["id"]))

    print("[step] sources_articles: get/update")
    _check(client.get(f"/api/v1/catalog/sources_articles/{article['source']['id']}"), 200)
    updated_article = _check(
        client.put(
            f"/api/v1/catalog/sources_articles/{article['source']['id']}",
            json={"title": f"Metformin review updated {suffix}"},
        ),
        200,
    )
    if updated_article.get("title") != f"Metformin review updated {suffix}":
        print(f"[fail] sources_articles update mismatch: {updated_article}")
        return 1

    print("[step] sources_raw_texts: create")
    raw = _check(
        client.post(
            "/api/v1/catalog/sources_raw_texts",
            json={"title": f"Clinical note {suffix}", "text": f"Some clinical note {suffix}"},
        ),
        200,
    )
    created_ids["sources_raw_texts"].append(int(raw["source"]["id"]))

    print("[step] sources_raw_texts: get/update")
    _check(client.get(f"/api/v1/catalog/sources_raw_texts/{raw['source']['id']}"), 200)
    updated_raw = _check(
        client.put(
            f"/api/v1/catalog/sources_raw_texts/{raw['source']['id']}",
            json={"text": f"Some clinical note updated {suffix}"},
        ),
        200,
    )
    if updated_raw.get("text") != f"Some clinical note updated {suffix}":
        print(f"[fail] sources_raw_texts update mismatch: {updated_raw}")
        return 1

    print("[step] list endpoints")
    _check(client.get("/api/v1/catalog/lab_units?limit=10&offset=0"), 200)
    _check(client.get("/api/v1/catalog/lab_indicators?limit=10&offset=0"), 200)
    _check(client.get("/api/v1/catalog/diseases?limit=10&offset=0"), 200)
    _check(client.get("/api/v1/catalog/sources_articles?limit=10&offset=0"), 200)
    _check(client.get("/api/v1/catalog/sources_raw_texts?limit=10&offset=0"), 200)

    print("[step] db verification counts")
    with get_db_cursor(commit=False) as cur:
        for table in (
            "drugs",
            "lab_units",
            "lab_indicators",
            "diseases",
            "sources",
            "sources_articles",
            "sources_raw_texts",
        ):
            cur.execute(f"SELECT COUNT(*) AS c FROM {table}")
            print(f"- {table}: {cur.fetchone()['c']}")

        print("[step] db verification sample rows (created)")
        cur.execute(
            "SELECT id, name, synonyms FROM drugs WHERE id = %s",
            (created_ids["drugs"][0],),
        )
        print(f"- drugs.created: {cur.fetchone()}")

        cur.execute(
            "SELECT id, name, symbol, ucum_code FROM lab_units WHERE id = %s",
            (created_ids["lab_units"][0],),
        )
        print(f"- lab_units.created: {cur.fetchone()}")

        cur.execute(
            "SELECT id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high FROM lab_indicators WHERE id = %s",
            (created_ids["lab_indicators"][0],),
        )
        print(f"- lab_indicators.created: {cur.fetchone()}")

        cur.execute(
            "SELECT id, indicator_id, category, sex, age_min_years, age_max_years, min, max, source FROM lab_indicator_reference_ranges WHERE indicator_id = %s",
            (created_ids["lab_indicators"][0],),
        )
        print(f"- lab_indicator_reference_ranges.created: {cur.fetchall()}")

        cur.execute(
            "SELECT id, name, icd10_code FROM diseases WHERE id = %s",
            (created_ids["diseases"][0],),
        )
        print(f"- diseases.created: {cur.fetchone()}")

        cur.execute(
            """
            SELECT
                s.id AS source_id,
                s.source_type,
                a.doi,
                a.title
            FROM sources s
            JOIN sources_articles a ON a.source_id = s.id
            WHERE s.id = %s
            """,
            (created_ids["sources_articles"][0],),
        )
        print(f"- sources_articles.created: {cur.fetchone()}")

        cur.execute(
            """
            SELECT
                s.id AS source_id,
                s.source_type,
                r.title,
                r.text
            FROM sources s
            JOIN sources_raw_texts r ON r.source_id = s.id
            WHERE s.id = %s
            """,
            (created_ids["sources_raw_texts"][0],),
        )
        print(f"- sources_raw_texts.created: {cur.fetchone()}")

    if not args.keep:
        print("[step] delete created rows")
        for source_id in created_ids["sources_articles"]:
            _check(client.delete(f"/api/v1/catalog/sources_articles/{source_id}"), 200)
        for source_id in created_ids["sources_raw_texts"]:
            _check(client.delete(f"/api/v1/catalog/sources_raw_texts/{source_id}"), 200)
        for disease_id in created_ids["diseases"]:
            _check(client.delete(f"/api/v1/catalog/diseases/{disease_id}"), 200)
        for indicator_id in created_ids["lab_indicators"]:
            _check(client.delete(f"/api/v1/catalog/lab_indicators/{indicator_id}"), 200)
        for unit_id in created_ids["lab_units"]:
            _check(client.delete(f"/api/v1/catalog/lab_units/{unit_id}"), 200)
        for drug_id in created_ids["drugs"]:
            _check(client.delete(f"/api/v1/catalog/drugs/{drug_id}"), 200)

    print("[ok] catalog smoke passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
