import logging
from typing import Any, Callable
from psycopg2.extras import Json


def try_insert_execution_log(*, get_db_cursor: Callable[..., Any], logger: logging.Logger, **fields) -> None:
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """
                INSERT INTO execution_logs (
                    request_id,
                    doc_id,
                    endpoint,
                    operation,
                    model_used,
                    prompt_version,
                    models_extractor,
                    models_critic,
                    models_parser_fix,
                    models_recommender,
                    tokens_input,
                    tokens_output,
                    cost_usd,
                    pricing_source,
                    retrieval_mode,
                    retrieval_conditions,
                    retrieval_matched_targets,
                    retrieval_treats_rows,
                    retrieval_contra_edges,
                    execution_time_ms,
                    request_data,
                    response_data
                ) VALUES (
                    %(request_id)s,
                    %(doc_id)s,
                    %(endpoint)s,
                    %(operation)s,
                    %(model_used)s,
                    %(prompt_version)s,
                    %(models_extractor)s,
                    %(models_critic)s,
                    %(models_parser_fix)s,
                    %(models_recommender)s,
                    %(tokens_input)s,
                    %(tokens_output)s,
                    %(cost_usd)s,
                    %(pricing_source)s,
                    %(retrieval_mode)s,
                    %(retrieval_conditions)s,
                    %(retrieval_matched_targets)s,
                    %(retrieval_treats_rows)s,
                    %(retrieval_contra_edges)s,
                    %(execution_time_ms)s,
                    %(request_data)s,
                    %(response_data)s
                )
                """,
                {
                    **fields,
                    "request_data": Json(fields.get("request_data")) if fields.get("request_data") else None,
                    "response_data": Json(fields.get("response_data")) if fields.get("response_data") else None,
                },
            )
    except Exception as e:
        logger.warning("[execution_logs] insert failed: %s", e)
