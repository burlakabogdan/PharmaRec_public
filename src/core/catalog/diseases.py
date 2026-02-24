from typing import Any, Callable

from fastapi import HTTPException

from src.core.catalog.db import db_unique_violation, execute_returning_one, select_many, select_one


def list_diseases(*, get_db_cursor: Callable[..., Any], limit: int = 100, offset: int = 0) -> list[dict]:
    return select_many(
        get_db_cursor=get_db_cursor,
        query="SELECT id, name, icd10_code, created_at FROM diseases ORDER BY id LIMIT %s OFFSET %s",
        params=(limit, offset),
    )


def get_disease(*, get_db_cursor: Callable[..., Any], disease_id: int) -> dict:
    row = select_one(
        get_db_cursor=get_db_cursor,
        query="SELECT id, name, icd10_code, created_at FROM diseases WHERE id = %s",
        params=(disease_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="disease not found")
    return row


def create_disease(*, get_db_cursor: Callable[..., Any], payload: Any) -> dict:
    try:
        row = execute_returning_one(
            get_db_cursor=get_db_cursor,
            query="""
            INSERT INTO diseases (name, icd10_code)
            VALUES (%s, %s)
            RETURNING id, name, icd10_code, created_at
            """,
            params=(payload.name, payload.icd10_code),
        )
        return row
    except Exception as e:
        if db_unique_violation(e):
            raise HTTPException(status_code=409, detail="disease name already exists")
        raise


def update_disease(*, get_db_cursor: Callable[..., Any], disease_id: int, payload: Any) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="no fields to update")

    sets: list[str] = []
    values: list = []
    for col in ("name", "icd10_code"):
        if col in fields:
            sets.append(f"{col} = %s")
            values.append(fields[col])

    try:
        row = execute_returning_one(
            get_db_cursor=get_db_cursor,
            query=f"UPDATE diseases SET {', '.join(sets)} WHERE id = %s RETURNING id, name, icd10_code, created_at",
            params=tuple(values + [disease_id]),
        )
        if not row:
            raise HTTPException(status_code=404, detail="disease not found")
        return row
    except Exception as e:
        if db_unique_violation(e):
            raise HTTPException(status_code=409, detail="disease name already exists")
        raise


def delete_disease(*, get_db_cursor: Callable[..., Any], disease_id: int) -> dict:
    row = execute_returning_one(
        get_db_cursor=get_db_cursor,
        query="DELETE FROM diseases WHERE id = %s RETURNING id",
        params=(disease_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="disease not found")
    return {"deleted": True, "id": int(row["id"])}
