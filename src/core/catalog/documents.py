from typing import Any, Callable
import logging

from src.core.catalog.db import select_many

logger = logging.getLogger(__name__)


def list_documents(*, get_db_cursor: Callable[..., Any], limit: int = 100, offset: int = 0) -> list[dict]:
    """
    List documents with their source information (articles or raw texts).
    Returns documents with title, UUID, source type, and source details.
    """
    with get_db_cursor() as cur:
        # First check if documents table has any data
        cur.execute("SELECT COUNT(*) as count FROM documents")
        count_result = cur.fetchone()
        doc_count = count_result['count'] if count_result else 0
        logger.info(f"Total documents in database: {doc_count}")
        
        cur.execute(
            """
            SELECT 
                d.id,
                d.title,
                d.source_id,
                d.created_at,
                s.source_type,
                CASE 
                    WHEN s.source_type = 'article' THEN sa.title
                    WHEN s.source_type = 'raw_text' THEN srt.title
                    ELSE NULL
                END as source_title,
                CASE 
                    WHEN s.source_type = 'article' THEN sa.authors
                    ELSE NULL
                END as source_authors,
                CASE 
                    WHEN s.source_type = 'article' THEN sa.journal
                    ELSE NULL
                END as source_journal,
                CASE 
                    WHEN s.source_type = 'article' THEN sa.year
                    ELSE NULL
                END as source_year
            FROM documents d
            JOIN sources s ON d.source_id = s.id
            LEFT JOIN sources_articles sa ON s.id = sa.source_id
            LEFT JOIN sources_raw_texts srt ON s.id = srt.source_id
            ORDER BY d.created_at DESC
            LIMIT %s OFFSET %s
            """,
            (limit, offset),
        )
        rows = cur.fetchall()
        
        result = []
        for row in rows:
            doc = {
                "id": str(row['id']),  # UUID to string
                "title": row['title'],
                "source_id": row['source_id'],
                "created_at": row['created_at'].isoformat() if row['created_at'] else None,
                "source_type": row['source_type'],
                "source_title": row['source_title'],
                "source_authors": row['source_authors'],
                "source_journal": row['source_journal'],
                "source_year": row['source_year'],
            }
            result.append(doc)
        
        return result
