from typing import Any, Callable


def db_unique_violation(exc: Exception) -> bool:
    if exc.__class__.__name__ in {"UniqueViolation"}:
        return True
    if getattr(exc, "pgcode", None) == "23505":
        return True
    cause = getattr(exc, "__cause__", None)
    if cause and getattr(cause, "pgcode", None) == "23505":
        return True
    return False


def db_foreign_key_violation(exc: Exception) -> bool:
    if exc.__class__.__name__ in {"ForeignKeyViolation"}:
        return True
    if getattr(exc, "pgcode", None) == "23503":
        return True
    cause = getattr(exc, "__cause__", None)
    if cause and getattr(cause, "pgcode", None) == "23503":
        return True
    return False


def select_many(*, get_db_cursor: Callable[..., Any], query: str, params: tuple | None = None) -> list[dict]:
    with get_db_cursor(commit=False) as cur:
        cur.execute(query, params or ())
        return list(cur.fetchall() or [])


def select_one(*, get_db_cursor: Callable[..., Any], query: str, params: tuple) -> dict | None:
    with get_db_cursor(commit=False) as cur:
        cur.execute(query, params)
        return cur.fetchone()


def execute_returning_one(*, get_db_cursor: Callable[..., Any], query: str, params: tuple) -> dict | None:
    with get_db_cursor(commit=True) as cur:
        cur.execute(query, params)
        return cur.fetchone()
