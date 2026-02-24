from typing import Any, Callable

from fastapi import HTTPException

from src.core.catalog.db import db_unique_violation, execute_returning_one, select_many, select_one


def source_ref(*, source_type: str, source_id: int) -> dict:
    return {"type": source_type, "id": int(source_id)}


def article_row_to_response(row: dict) -> dict:
    return {
        "source": source_ref(source_type="article", source_id=int(row["source_id"])),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "title": row["title"],
        "authors": row.get("authors"),
        "doi": row.get("doi"),
        "journal": row.get("journal"),
        "year": row.get("year"),
        "pages": row.get("pages"),
        "article_text": row.get("article_text"),
        "pdf_url": row.get("pdf_url"),
        "ingested": row.get("ingested"),
    }


def raw_text_row_to_response(row: dict) -> dict:
    return {
        "source": source_ref(source_type="raw_text", source_id=int(row["source_id"])),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "title": row["title"],
        "text": row["text"],
        "ingested": row.get("ingested"),
    }


def list_sources_articles(*, get_db_cursor: Callable[..., Any], limit: int = 100, offset: int = 0) -> list[dict]:
    rows = select_many(
        get_db_cursor=get_db_cursor,
        query="""
        SELECT
            s.id AS source_id,
            s.created_at,
            s.updated_at,
            a.title,
            a.authors,
            a.doi,
            a.journal,
            a.year,
            a.pages,
            a.article_text,
            a.pdf_url,
            a.ingested
        FROM sources s
        JOIN sources_articles a ON a.source_id = s.id
        WHERE s.source_type = 'article'
        ORDER BY s.id
        LIMIT %s OFFSET %s
        """,
        params=(limit, offset),
    )
    return [article_row_to_response(r) for r in rows]


def get_source_article(*, get_db_cursor: Callable[..., Any], source_id: int) -> dict:
    row = select_one(
        get_db_cursor=get_db_cursor,
        query="""
        SELECT
            s.id AS source_id,
            s.created_at,
            s.updated_at,
            a.title,
            a.authors,
            a.doi,
            a.journal,
            a.year,
            a.pages,
            a.article_text,
            a.pdf_url,
            a.ingested
        FROM sources s
        JOIN sources_articles a ON a.source_id = s.id
        WHERE s.id = %s AND s.source_type = 'article'
        """,
        params=(source_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="source_article not found")
    return article_row_to_response(row)


def create_source_article(*, get_db_cursor: Callable[..., Any], payload: Any) -> dict:
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute("INSERT INTO sources (source_type) VALUES ('article') RETURNING id, created_at, updated_at")
            srow = cur.fetchone()
            source_id = int(srow["id"])

            cur.execute(
                """
                INSERT INTO sources_articles (
                    source_id,
                    title,
                    authors,
                    doi,
                    journal,
                    year,
                    pages,
                    article_text,
                    pdf_url
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING source_id, title, authors, doi, journal, year, pages, article_text, pdf_url, ingested
                """,
                (
                    source_id,
                    payload.title,
                    payload.authors,
                    payload.doi,
                    payload.journal,
                    payload.year,
                    payload.pages,
                    payload.article_text,
                    payload.pdf_url,
                ),
            )
            arow = cur.fetchone()

            return article_row_to_response(
                {
                    **arow,
                    "created_at": srow["created_at"],
                    "updated_at": srow["updated_at"],
                }
            )
    except Exception as e:
        if db_unique_violation(e):
            raise HTTPException(status_code=409, detail="article doi already exists")
        raise


def update_source_article(*, get_db_cursor: Callable[..., Any], source_id: int, payload: Any) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="no fields to update")

    existing = select_one(
        get_db_cursor=get_db_cursor,
        query="SELECT title FROM sources_articles WHERE source_id = %s",
        params=(source_id,),
    )
    if not existing:
        raise HTTPException(status_code=404, detail="source_article not found")

    effective_title = fields["title"] if "title" in fields else existing.get("title")
    if not effective_title:
        raise HTTPException(status_code=400, detail="title is required")

    allowed_cols = {
        "title",
        "authors",
        "doi",
        "journal",
        "year",
        "pages",
        "article_text",
        "pdf_url",
    }
    sets: list[str] = []
    values: list = []
    for col, val in fields.items():
        if col not in allowed_cols:
            continue
        sets.append(f"{col} = %s")
        values.append(val)

    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                f"""
                UPDATE sources_articles
                SET {', '.join(sets)}
                WHERE source_id = %s
                RETURNING source_id, title, authors, doi, journal, year, pages, article_text, pdf_url, ingested
                """,
                tuple(values + [source_id]),
            )
            arow = cur.fetchone()
            if not arow:
                raise HTTPException(status_code=404, detail="source_article not found")

            cur.execute(
                "UPDATE sources SET updated_at = NOW() WHERE id = %s AND source_type = 'article' RETURNING created_at, updated_at",
                (source_id,),
            )
            srow = cur.fetchone()
            if not srow:
                raise HTTPException(status_code=404, detail="source_article not found")

            return article_row_to_response(
                {
                    **arow,
                    "created_at": srow["created_at"],
                    "updated_at": srow["updated_at"],
                }
            )
    except Exception as e:
        if db_unique_violation(e):
            raise HTTPException(status_code=409, detail="article doi already exists")
        raise


def delete_source_article(*, get_db_cursor: Callable[..., Any], source_id: int) -> dict:
    row = execute_returning_one(
        get_db_cursor=get_db_cursor,
        query="DELETE FROM sources WHERE id = %s AND source_type = 'article' RETURNING id",
        params=(source_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="source_article not found")
    return {"deleted": True, "source": source_ref(source_type="article", source_id=int(row["id"]))}


def list_sources_raw_texts(*, get_db_cursor: Callable[..., Any], limit: int = 100, offset: int = 0) -> list[dict]:
    rows = select_many(
        get_db_cursor=get_db_cursor,
        query="""
        SELECT
            s.id AS source_id,
            s.created_at,
            s.updated_at,
            r.title,
            r.text,
            r.ingested
        FROM sources s
        JOIN sources_raw_texts r ON r.source_id = s.id
        WHERE s.source_type = 'raw_text'
        ORDER BY s.id
        LIMIT %s OFFSET %s
        """,
        params=(limit, offset),
    )
    return [raw_text_row_to_response(r) for r in rows]


def get_source_raw_text(*, get_db_cursor: Callable[..., Any], source_id: int) -> dict:
    row = select_one(
        get_db_cursor=get_db_cursor,
        query="""
        SELECT
            s.id AS source_id,
            s.created_at,
            s.updated_at,
            r.title,
            r.text,
            r.ingested
        FROM sources s
        JOIN sources_raw_texts r ON r.source_id = s.id
        WHERE s.id = %s AND s.source_type = 'raw_text'
        """,
        params=(source_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="source_raw_text not found")
    return raw_text_row_to_response(row)


def create_source_raw_text(*, get_db_cursor: Callable[..., Any], payload: Any) -> dict:
    with get_db_cursor(commit=True) as cur:
        cur.execute("INSERT INTO sources (source_type) VALUES ('raw_text') RETURNING id, created_at, updated_at")
        srow = cur.fetchone()
        source_id = int(srow["id"])

        cur.execute(
            """
            INSERT INTO sources_raw_texts (source_id, title, text)
            VALUES (%s, %s, %s)
            RETURNING source_id, title, text, ingested
            """,
            (source_id, payload.title, payload.text),
        )
        rrow = cur.fetchone()

        return raw_text_row_to_response(
            {
                **rrow,
                "created_at": srow["created_at"],
                "updated_at": srow["updated_at"],
            }
        )


def update_source_raw_text(*, get_db_cursor: Callable[..., Any], source_id: int, payload: Any) -> dict:
    fields = payload.model_dump(exclude_unset=True)
    if not fields:
        raise HTTPException(status_code=400, detail="no fields to update")

    existing = select_one(
        get_db_cursor=get_db_cursor,
        query="SELECT title, text FROM sources_raw_texts WHERE source_id = %s",
        params=(source_id,),
    )
    if not existing:
        raise HTTPException(status_code=404, detail="source_raw_text not found")

    effective_title = fields["title"] if "title" in fields else existing.get("title")
    effective_text = fields["text"] if "text" in fields else existing.get("text")
    if not effective_title:
        raise HTTPException(status_code=400, detail="title is required")
    if not effective_text:
        raise HTTPException(status_code=400, detail="text is required")

    allowed_cols = {"title", "text"}
    sets: list[str] = []
    values: list = []
    for col, val in fields.items():
        if col not in allowed_cols:
            continue
        sets.append(f"{col} = %s")
        values.append(val)

    with get_db_cursor(commit=True) as cur:
        cur.execute(
            f"""
            UPDATE sources_raw_texts
            SET {', '.join(sets)}
            WHERE source_id = %s
            RETURNING source_id, title, text, ingested
            """,
            tuple(values + [source_id]),
        )
        rrow = cur.fetchone()
        if not rrow:
            raise HTTPException(status_code=404, detail="source_raw_text not found")

        cur.execute(
            "UPDATE sources SET updated_at = NOW() WHERE id = %s AND source_type = 'raw_text' RETURNING created_at, updated_at",
            (source_id,),
        )
        srow = cur.fetchone()
        if not srow:
            raise HTTPException(status_code=404, detail="source_raw_text not found")

        return raw_text_row_to_response(
            {
                **rrow,
                "created_at": srow["created_at"],
                "updated_at": srow["updated_at"],
            }
        )


def delete_source_raw_text(*, get_db_cursor: Callable[..., Any], source_id: int) -> dict:
    row = execute_returning_one(
        get_db_cursor=get_db_cursor,
        query="DELETE FROM sources WHERE id = %s AND source_type = 'raw_text' RETURNING id",
        params=(source_id,),
    )
    if not row:
        raise HTTPException(status_code=404, detail="source_raw_text not found")
    return {"deleted": True, "source": source_ref(source_type="raw_text", source_id=int(row["id"]))}


def list_pending_sources(*, get_db_cursor: Callable[..., Any]) -> list[dict]:
    """
    Returns a unified list of sources that have ingested = false or NULL.
    Each item is: {"type": "article"|"raw_text", "id": int}
    """
    pending = []
    
    # Check articles
    rows_articles = select_many(
        get_db_cursor=get_db_cursor,
        query="SELECT source_id FROM sources_articles WHERE ingested IS NOT TRUE",
    )
    for r in rows_articles:
        pending.append({"type": "article", "id": int(r["source_id"])})
        
    # Check raw texts
    rows_raw = select_many(
        get_db_cursor=get_db_cursor,
        query="SELECT source_id FROM sources_raw_texts WHERE ingested IS NOT TRUE",
    )
    for r in rows_raw:
        pending.append({"type": "raw_text", "id": int(r["source_id"])})
        
    return pending
