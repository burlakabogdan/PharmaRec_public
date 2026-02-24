import logging
import time
import uuid
from typing import Any, Callable, Optional

from fastapi import HTTPException

from src.core.ingest_persistence import save_results_to_db as core_save_results_to_db
from src.core.llm_factory import get_cost_tracker, reset_cost_tracker
from src.models.schemas import IngestRequest, SourceDocumentRef
from src.core.catalog.sources import list_pending_sources


def _update_source_ingested_status(
    get_db_cursor: Callable[..., Any],
    source_id: int,
    source_type: str,
    status: bool,
    logger: logging.Logger,
):
    table = "sources_articles" if source_type == "article" else "sources_raw_texts"
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                f"UPDATE {table} SET ingested = %s WHERE source_id = %s",
                (status, source_id),
            )
    except Exception as e:
        logger.error(f"Failed to update ingested status for {source_type} {source_id}: {e}")


def ingest_text(
    *,
    request: IngestRequest,
    graph: Any,
    get_db_cursor: Callable[..., Any],
    get_settings: Callable[..., Any],
    logger: logging.Logger,
    try_insert_execution_log: Optional[Callable[..., None]] = None,
) -> dict:
    """
    Saves graph results to the database.
    """
    doc_id = str(uuid.uuid4())
    request_id = str(uuid.uuid4())
    start = time.perf_counter()

    reset_cost_tracker()

    text_to_ingest: str | None = None
    title: str | None = None
    source_id: int | None = None

    if request.source:
        source_type = str(request.source.type)
        source_id = int(request.source.id)
        with get_db_cursor(commit=False) as cur:
            cur.execute(
                "SELECT id::text AS id FROM documents WHERE source_id = %s",
                (source_id,),
            )
            row = cur.fetchone()
            if row and row.get("id"):
                doc_id = str(row["id"])

        with get_db_cursor(commit=False) as cur:
            if source_type == "article":
                cur.execute(
                    """
                    SELECT
                        s.id AS source_id,
                        s.source_type AS source_type,
                        a.title AS title,
                        a.article_text AS text
                    FROM sources s
                    JOIN sources_articles a ON a.source_id = s.id
                    WHERE s.id = %s AND s.source_type = 'article'
                    """,
                    (source_id,),
                )
            elif source_type == "raw_text":
                cur.execute(
                    """
                    SELECT
                        s.id AS source_id,
                        s.source_type AS source_type,
                        r.title AS title,
                        r.text AS text
                    FROM sources s
                    JOIN sources_raw_texts r ON r.source_id = s.id
                    WHERE s.id = %s AND s.source_type = 'raw_text'
                    """,
                    (source_id,),
                )
            else:
                raise HTTPException(status_code=400, detail="unsupported source type")

            srow = cur.fetchone()
            if not srow:
                raise HTTPException(status_code=404, detail="source not found")

            title = srow.get("title")
            text_to_ingest = srow.get("text")

        if not text_to_ingest or not str(text_to_ingest).strip():
            raise HTTPException(status_code=400, detail="source has no text")

    else:
        text_to_ingest = request.text
        if not text_to_ingest or not str(text_to_ingest).strip():
            raise HTTPException(status_code=400, detail="text is required")
        if isinstance(request.metadata, dict):
            title = request.metadata.get("title")

    # Run the graph
    inputs = {"text": text_to_ingest, "model_override": request.model_override}

    # We run synchronously here for response, but DB save could be background
    # Note: StateGraph.invoke is sync.
    result = graph.invoke(inputs)

    # Save to DB (mocking background task for simple SQLite/Postgres logic)
    # Calling directly for now to ensure visibility without async DB driver complexity
    try:
        core_save_results_to_db(
            doc_id=doc_id,
            results=result,
            text=str(text_to_ingest),
            title=str(title) if title is not None else None,
            source_id=source_id,
            get_db_cursor=get_db_cursor,
            get_settings=get_settings,
            logger=logger,
        )
    except Exception as e:
        logger.exception("DB Error: %s", e)
        if source_id and source_type:
            _update_source_ingested_status(
                get_db_cursor=get_db_cursor,
                source_id=source_id,
                source_type=source_type,
                status=False,
                logger=logger,
            )
        raise e

    if source_id and source_type:
        _update_source_ingested_status(
            get_db_cursor=get_db_cursor,
            source_id=source_id,
            source_type=source_type,
            status=True,
            logger=logger,
        )

    tracker = get_cost_tracker()
    calls = tracker.calls
    pricing_methods = {c.get("pricing_method", "unknown") for c in calls}
    pricing_str = "|".join(sorted(pricing_methods)) if pricing_methods else "none"
    tokens_input = sum(int(c.get("input_tokens", 0) or 0) for c in calls)
    tokens_output = sum(int(c.get("output_tokens", 0) or 0) for c in calls)
    models_extractor = sorted(
        {
            c.get("model")
            for c in calls
            if (c.get("pipeline_role") or "unknown") == "extractor" and c.get("model")
        }
    )
    models_critic = sorted(
        {
            c.get("model")
            for c in calls
            if (c.get("pipeline_role") or "unknown") == "critic" and c.get("model")
        }
    )
    models_parser_fix = sorted(
        {
            c.get("model")
            for c in calls
            if (c.get("pipeline_role") or "unknown") == "parser_fix" and c.get("model")
        }
    )

    if try_insert_execution_log:
        try_insert_execution_log(
            request_id=request_id,
            doc_id=doc_id,
            endpoint="/api/v1/ingest",
            operation="ingest",
            model_used=(result.get("model_used") or "unknown"),
            prompt_version="v1",
            models_extractor="|".join(models_extractor) if models_extractor else None,
            models_critic="|".join(models_critic) if models_critic else None,
            models_parser_fix="|".join(models_parser_fix) if models_parser_fix else None,
            models_recommender=None,
            tokens_input=tokens_input,
            tokens_output=tokens_output,
            cost_usd=round(float(tracker.total_cost or 0.0), 6),
            pricing_source=pricing_str,
            retrieval_mode=None,
            retrieval_conditions=None,
            retrieval_matched_targets=None,
            retrieval_treats_rows=None,
            retrieval_contra_edges=None,
            execution_time_ms=int((time.perf_counter() - start) * 1000),
        )

    return {
        "status": "success",
        "doc_id": doc_id,
        "model_used": result.get("model_used"),
        "processed_facts": len(result.get("valid_facts", [])),
        "quarantined_facts": len(result.get("quarantine_facts", [])),
    }


def batch_ingest_unprocessed(
    *,
    graph: Any,
    get_db_cursor: Callable[..., Any],
    get_settings: Callable[..., Any],
    logger: logging.Logger,
    try_insert_execution_log: Optional[Callable[..., None]] = None,
) -> dict:
    """
    Finds all sources with ingested=false and runs ingestion logic for each.
    """
    pending = list_pending_sources(get_db_cursor=get_db_cursor)
    results = {"total": len(pending), "success": 0, "failed": 0, "details": []}

    for item in pending:
        source_id = item["id"]
        source_type = item["type"]
        try:
            req = IngestRequest(source=SourceDocumentRef(type=source_type, id=source_id))
            ingest_result = ingest_text(
                request=req,
                graph=graph,
                get_db_cursor=get_db_cursor,
                get_settings=get_settings,
                logger=logger,
                try_insert_execution_log=try_insert_execution_log,
            )
            results["success"] += 1
            results["details"].append(
                {"id": source_id, "type": source_type, "status": "success", "result": ingest_result}
            )
        except Exception as e:
            results["failed"] += 1
            results["details"].append(
                {"id": source_id, "type": source_type, "status": "failed", "error": str(e)}
            )
            logger.error(f"Batch ingestion failed for {source_type} {source_id}: {e}")

    return results
