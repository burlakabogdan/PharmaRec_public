from typing import Any, Callable

from fastapi import HTTPException

from src.core.catalog.db import db_foreign_key_violation, db_unique_violation, execute_returning_one, select_many, select_one


def list_lab_units(*, get_db_cursor: Callable[..., Any], limit: int = 100, offset: int = 0) -> list[dict]:
    return select_many(
        get_db_cursor=get_db_cursor,
        query="SELECT id, name, symbol, ucum_code, created_at FROM lab_units ORDER BY id LIMIT %s OFFSET %s",
        params=(limit, offset),
    )


def get_lab_unit(*, get_db_cursor: Callable[..., Any], unit_id: int) -> dict:
    row = select_one(
        get_db_cursor=get_db_cursor,
        query="SELECT id, name, symbol, ucum_code, created_at FROM lab_units WHERE id = %s",
        params=(unit_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="lab_unit not found")
    return row


def create_lab_unit(*, get_db_cursor: Callable[..., Any], payload: Any) -> dict:
    try:
        row = execute_returning_one(
            get_db_cursor=get_db_cursor,
            query="""
            INSERT INTO lab_units (name, symbol, ucum_code)
            VALUES (%s, %s, %s)
            RETURNING id, name, symbol, ucum_code, created_at
            """,
            params=(payload.name, payload.symbol, payload.ucum_code),
        )
        return row
    except Exception as e:
        if db_unique_violation(e):
            raise HTTPException(status_code=409, detail="lab_unit name or ucum_code already exists")
        raise


def update_lab_unit(*, get_db_cursor: Callable[..., Any], unit_id: int, payload: Any) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="no fields to update")

    sets: list[str] = []
    values: list = []
    for col in ("name", "symbol", "ucum_code"):
        if col in fields:
            sets.append(f"{col} = %s")
            values.append(fields[col])

    try:
        row = execute_returning_one(
            get_db_cursor=get_db_cursor,
            query=f"UPDATE lab_units SET {', '.join(sets)} WHERE id = %s RETURNING id, name, symbol, ucum_code, created_at",
            params=tuple(values + [unit_id]),
        )
        if not row:
            raise HTTPException(status_code=404, detail="lab_unit not found")
        return row
    except Exception as e:
        if db_unique_violation(e):
            raise HTTPException(status_code=409, detail="lab_unit name or ucum_code already exists")
        raise


def delete_lab_unit(*, get_db_cursor: Callable[..., Any], unit_id: int) -> dict:
    row = execute_returning_one(
        get_db_cursor=get_db_cursor,
        query="DELETE FROM lab_units WHERE id = %s RETURNING id",
        params=(unit_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="lab_unit not found")
    return {"deleted": True, "id": int(row["id"])}


def list_lab_indicators(*, get_db_cursor: Callable[..., Any], limit: int = 100, offset: int = 0) -> list[dict]:
    return select_many(
        get_db_cursor=get_db_cursor,
        query="""
        SELECT id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high, created_at
        FROM lab_indicators
        ORDER BY id
        LIMIT %s OFFSET %s
        """,
        params=(limit, offset),
    )


def get_lab_indicator(*, get_db_cursor: Callable[..., Any], indicator_id: int) -> dict:
    row = select_one(
        get_db_cursor=get_db_cursor,
        query="SELECT id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high, created_at FROM lab_indicators WHERE id = %s",
        params=(indicator_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="lab_indicator not found")
    return row


def create_lab_indicator(*, get_db_cursor: Callable[..., Any], payload: Any) -> dict:
    try:
        row = execute_returning_one(
            get_db_cursor=get_db_cursor,
            query="""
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
            RETURNING id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high, created_at
            """,
            params=(
                payload.code,
                payload.name,
                payload.default_unit_id,
                payload.loinc_code,
                payload.synonyms,
                payload.description,
                payload.critical_low,
                payload.critical_high,
            ),
        )
        return row
    except Exception as e:
        if db_foreign_key_violation(e):
            raise HTTPException(status_code=400, detail="default_unit_id not found")
        if db_unique_violation(e):
            raise HTTPException(status_code=409, detail="lab_indicator code already exists")
        raise


def update_lab_indicator(*, get_db_cursor: Callable[..., Any], indicator_id: int, payload: Any) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="no fields to update")

    sets: list[str] = []
    values: list = []
    for col in (
        "code",
        "name",
        "default_unit_id",
        "loinc_code",
        "synonyms",
        "description",
        "critical_low",
        "critical_high",
    ):
        if col in fields:
            sets.append(f"{col} = %s")
            values.append(fields[col])

    try:
        row = execute_returning_one(
            get_db_cursor=get_db_cursor,
            query=f"UPDATE lab_indicators SET {', '.join(sets)} WHERE id = %s RETURNING id, code, name, default_unit_id, loinc_code, synonyms, description, critical_low, critical_high, created_at",
            params=tuple(values + [indicator_id]),
        )
        if not row:
            raise HTTPException(status_code=404, detail="lab_indicator not found")
        return row
    except Exception as e:
        if db_foreign_key_violation(e):
            raise HTTPException(status_code=400, detail="default_unit_id not found")
        if db_unique_violation(e):
            raise HTTPException(status_code=409, detail="lab_indicator code already exists")
        raise


def delete_lab_indicator(*, get_db_cursor: Callable[..., Any], indicator_id: int) -> dict:
    row = execute_returning_one(
        get_db_cursor=get_db_cursor,
        query="DELETE FROM lab_indicators WHERE id = %s RETURNING id",
        params=(indicator_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="lab_indicator not found")
    return {"deleted": True, "id": int(row["id"])}


def list_lab_indicator_reference_ranges(
    *, get_db_cursor: Callable[..., Any], indicator_id: int, limit: int = 100, offset: int = 0
) -> list[dict]:
    return select_many(
        get_db_cursor=get_db_cursor,
        query="""
        SELECT id, indicator_id, category, sex, age_min_years, age_max_years, min, max, source
        FROM lab_indicator_reference_ranges
        WHERE indicator_id = %s
        ORDER BY id
        LIMIT %s OFFSET %s
        """,
        params=(indicator_id, limit, offset),
    )


def create_lab_indicator_reference_range(
    *, get_db_cursor: Callable[..., Any], indicator_id: int, payload: Any
) -> dict:
    try:
        row = execute_returning_one(
            get_db_cursor=get_db_cursor,
            query="""
            INSERT INTO lab_indicator_reference_ranges (
                indicator_id,
                category,
                sex,
                age_min_years,
                age_max_years,
                min,
                max,
                source
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, indicator_id, category, sex, age_min_years, age_max_years, min, max, source
            """,
            params=(
                indicator_id,
                payload.category,
                payload.sex,
                payload.age_min_years,
                payload.age_max_years,
                payload.min,
                payload.max,
                payload.source,
            ),
        )
        return row
    except Exception as e:
        if db_foreign_key_violation(e):
            raise HTTPException(status_code=400, detail="indicator_id not found")
        raise


def update_lab_indicator_reference_range(
    *, get_db_cursor: Callable[..., Any], indicator_id: int, range_id: int, payload: Any
) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="no fields to update")

    existing = select_one(
        get_db_cursor=get_db_cursor,
        query="""
        SELECT id, indicator_id, category, sex, age_min_years, age_max_years, min, max, source
        FROM lab_indicator_reference_ranges
        WHERE id = %s AND indicator_id = %s
        """,
        params=(range_id, indicator_id),
    )
    if not existing:
        raise HTTPException(status_code=404, detail="reference_range not found")

    effective_category = fields.get("category", existing.get("category"))
    effective_sex = fields.get("sex", existing.get("sex"))
    if not effective_category:
        raise HTTPException(status_code=400, detail="category is required")
    if not effective_sex:
        raise HTTPException(status_code=400, detail="sex is required")

    sets: list[str] = []
    values: list = []
    for col in ("category", "sex", "age_min_years", "age_max_years", "min", "max", "source"):
        if col in fields:
            sets.append(f"{col} = %s")
            values.append(fields[col])

    row = execute_returning_one(
        get_db_cursor=get_db_cursor,
        query=f"""
        UPDATE lab_indicator_reference_ranges
        SET {', '.join(sets)}
        WHERE id = %s AND indicator_id = %s
        RETURNING id, indicator_id, category, sex, age_min_years, age_max_years, min, max, source
        """,
        params=tuple(values + [range_id, indicator_id]),
    )
    if not row:
        raise HTTPException(status_code=404, detail="reference_range not found")
    return row


def delete_lab_indicator_reference_range(
    *, get_db_cursor: Callable[..., Any], indicator_id: int, range_id: int
) -> dict:
    row = execute_returning_one(
        get_db_cursor=get_db_cursor,
        query="DELETE FROM lab_indicator_reference_ranges WHERE id = %s AND indicator_id = %s RETURNING id",
        params=(range_id, indicator_id),
    )
    if not row:
        raise HTTPException(status_code=404, detail="reference_range not found")
    return {"deleted": True, "id": int(row["id"])}
