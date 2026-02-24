import logging
from typing import Dict, Optional, Any, Callable
from src.models.schemas import ClearDataRequest, ClearDataResponse

logger = logging.getLogger(__name__)

GRAPH_TABLES = [
    "execution_logs",
    "quarantine",
    "edges",
    "nodes",
    "documents",
]

CATALOG_TABLES = [
    "sources_raw_texts",
    "sources_articles",
    "sources",
    "lab_indicator_reference_ranges",
    "lab_indicators",
    "lab_units",
    "drugs",
    "diseases",
]


def _count_rows(cur: Any, *, schema: str, table: str) -> Optional[int]:
    try:
        cur.execute(f"SELECT COUNT(*) AS cnt FROM {schema}.{table}")
        row = cur.fetchone()
        return int(row["cnt"]) if row and "cnt" in row else None
    except Exception:
        return None


def _get_counts(cur: Any, schema: str, tables: list[str]) -> Dict[str, Optional[int]]:
    counts = {}
    for t in tables:
        counts[t] = _count_rows(cur, schema=schema, table=t)
    return counts


def clear_database_data(
    request: ClearDataRequest,
    get_db_cursor: Callable,
    schema: str = "public",
) -> ClearDataResponse:
    if request.mode == "graph":
        tables_to_clear = GRAPH_TABLES
    elif request.mode == "full":
        tables_to_clear = GRAPH_TABLES + CATALOG_TABLES
    else:
        # Fallback if mode is somehow invalid
        tables_to_clear = GRAPH_TABLES

    counts_before = {}
    counts_after = {}

    try:
        # Pass commit=True to ensure changes are saved
        with get_db_cursor(commit=True) as cur:
            # Check existing tables
            cur.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = %s
                  AND table_type = 'BASE TABLE'
                """,
                (schema,),
            )
            existing = {r["table_name"] for r in (cur.fetchall() or [])}

            actual_tables = [t for t in tables_to_clear if t in existing]
            
            # Get counts before
            counts_before = _get_counts(cur, schema, actual_tables)

            if not actual_tables:
                return ClearDataResponse(
                    status="ok",
                    message="No tables found to clear",
                    counts_before={},
                    counts_after={},
                )

            # Important: the order in tables_to_clear is usually fine with CASCADE,
            # but we can reverse it to be safer (parents last) if needed.
            # In our list, parents (sources, lab_indicators) are already correctly positioned or handled by CASCADE.
            qualified_tables = [f"{schema}.{t}" for t in actual_tables]
            truncate_sql = f"TRUNCATE TABLE {', '.join(qualified_tables)} RESTART IDENTITY CASCADE"
            
            logger.info(f"Executing: {truncate_sql}")
            cur.execute(truncate_sql + ";")

            # Get counts after (within the same transaction it will show 0)
            counts_after = _get_counts(cur, schema, actual_tables)

        return ClearDataResponse(
            status="ok",
            message=f"Successfully cleared {len(actual_tables)} tables in '{request.mode}' mode",
            counts_before=counts_before,
            counts_after=counts_after,
        )

    except Exception as e:
        logger.error(f"Error clearing data: {e}")
        return ClearDataResponse(
            status="error",
            message=f"DB Error: {str(e)}",
            counts_before={},
            counts_after={},
        )


def get_recent_activity(cur: Any, limit: int = 5) -> list[dict]:
    cur.execute(
        """
        SELECT id, endpoint, operation, model_used, execution_time_ms, cost_usd,
               request_data, response_data, created_at
        FROM public.execution_logs
        ORDER BY created_at DESC
        LIMIT %s
        """,
        (limit,),
    )
    return cur.fetchall() or []


def get_dashboard_stats(cur: Any) -> Dict[str, Any]:
    return {
        "total_drugs": _count_rows(cur, schema="public", table="drugs") or 0,
        "total_labs": _count_rows(cur, schema="public", table="lab_indicators") or 0,
        "pending_reviews": _count_rows(cur, schema="public", table="quarantine") or 0,
        "documents_ingested": _count_rows(cur, schema="public", table="documents") or 0,
        "recent_activity": get_recent_activity(cur, limit=5),
    }
