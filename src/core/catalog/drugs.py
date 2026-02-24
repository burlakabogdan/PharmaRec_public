from typing import Any, Callable

from fastapi import HTTPException

from src.core.catalog.db import db_unique_violation, execute_returning_one, select_many, select_one


def list_drugs(*, get_db_cursor: Callable[..., Any], limit: int = 100, offset: int = 0) -> list[dict]:
    return select_many(
        get_db_cursor=get_db_cursor,
        query="SELECT id, name, synonyms, created_at FROM drugs ORDER BY id LIMIT %s OFFSET %s",
        params=(limit, offset),
    )


def get_drug(*, get_db_cursor: Callable[..., Any], drug_id: int) -> dict:
    row = select_one(
        get_db_cursor=get_db_cursor,
        query="SELECT id, name, synonyms, created_at FROM drugs WHERE id = %s",
        params=(drug_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="drug not found")
    return row


def create_drug(*, get_db_cursor: Callable[..., Any], payload: Any) -> dict:
    try:
        row = execute_returning_one(
            get_db_cursor=get_db_cursor,
            query="INSERT INTO drugs (name, synonyms) VALUES (%s, %s) RETURNING id, name, synonyms, created_at",
            params=(payload.name, payload.synonyms),
        )
        return row
    except Exception as e:
        if db_unique_violation(e):
            raise HTTPException(status_code=409, detail="drug name already exists")
        raise


def update_drug(*, get_db_cursor: Callable[..., Any], drug_id: int, payload: Any) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="no fields to update")

    sets: list[str] = []
    values: list = []
    if "name" in fields:
        sets.append("name = %s")
        values.append(fields["name"])
    if "synonyms" in fields:
        sets.append("synonyms = %s")
        values.append(fields["synonyms"])

    try:
        row = execute_returning_one(
            get_db_cursor=get_db_cursor,
            query=f"UPDATE drugs SET {', '.join(sets)} WHERE id = %s RETURNING id, name, synonyms, created_at",
            params=tuple(values + [drug_id]),
        )
        if not row:
            raise HTTPException(status_code=404, detail="drug not found")
        return row
    except Exception as e:
        if db_unique_violation(e):
            raise HTTPException(status_code=409, detail="drug name already exists")
        raise


def delete_drug(*, get_db_cursor: Callable[..., Any], drug_id: int) -> dict:
    row = execute_returning_one(
        get_db_cursor=get_db_cursor,
        query="DELETE FROM drugs WHERE id = %s RETURNING id",
        params=(drug_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="drug not found")
    return {"deleted": True, "id": int(row["id"])}
