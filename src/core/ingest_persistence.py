import json
import logging
import os
from typing import Any, Callable

import litellm


def save_results_to_db(
    *,
    doc_id: str,
    results: dict,
    text: str,
    title: str | None = None,
    source_id: int | None = None,
    get_db_cursor: Callable[..., Any],
    get_settings: Callable[[], Any],
    logger: logging.Logger,
) -> None:
    with get_db_cursor(commit=True) as cur:
        settings = get_settings()
        pending_embeddings: dict[tuple[str, str], int] = {}

        def _get_or_create_node_id(name: str, node_type: str) -> int:
            cur.execute(
                "INSERT INTO nodes (name, type) VALUES (%s, %s) ON CONFLICT (name, type) DO NOTHING RETURNING id",
                (name, node_type),
            )
            row = cur.fetchone()
            if row and "id" in row:
                node_id = row["id"]
            else:
                cur.execute("SELECT id FROM nodes WHERE name = %s AND type = %s", (name, node_type))
                node_id = cur.fetchone()["id"]

            cur.execute("SELECT embedding IS NULL AS needs_embedding FROM nodes WHERE id = %s", (node_id,))
            needs = cur.fetchone()["needs_embedding"]
            if needs:
                cache_key = (name, node_type)
                pending_embeddings.setdefault(cache_key, int(node_id))

            return int(node_id)

        cur.execute(
            """
            INSERT INTO documents (id, title, content_raw, source_id)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE
            SET
                title = COALESCE(EXCLUDED.title, documents.title),
                content_raw = EXCLUDED.content_raw,
                source_id = COALESCE(EXCLUDED.source_id, documents.source_id)
            """,
            (doc_id, title, text, source_id),
        )

        cur.execute("DELETE FROM edges WHERE source_doc_id = %s", (doc_id,))
        cur.execute("DELETE FROM quarantine WHERE source_doc_id = %s", (doc_id,))

        provider = results.get("model_used", "unknown")

        for fact in results.get("valid_facts", []):
            source_node_id = _get_or_create_node_id(fact["source"], "Source")
            target_node_id = _get_or_create_node_id(fact["target"], "Target")

            properties = {
                "context": fact.get("context", ""),
                "quote": fact.get("original_quote", ""),
                "quantitative_value": fact.get("quantitative_value"),
                "intensity": fact.get("intensity", "UNKNOWN"),
                "frequency": fact.get("frequency", "UNKNOWN"),
                "evidence_level": fact.get("evidence_level", "UNKNOWN"),
            }

            cur.execute(
                """
                INSERT INTO edges (source_id, target_id, relation, confidence_score, source_doc_id, model_used, properties)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    source_node_id,
                    target_node_id,
                    fact["relation"],
                    fact["confidence_score"],
                    doc_id,
                    provider,
                    json.dumps(properties),
                ),
            )

        for q_fact in results.get("quarantine_facts", []):
            cur.execute(
                """
                INSERT INTO quarantine (source_name, target_name, relation, original_text_chunk, confidence_score, reason, model_used, source_doc_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    q_fact["source"],
                    q_fact["target"],
                    q_fact["relation"],
                    q_fact["original_quote"],
                    q_fact["confidence_score"],
                    q_fact.get("reason"),
                    provider,
                    doc_id,
                ),
            )

        if (
            pending_embeddings
            and settings.EMBEDDING_PROVIDER
            and settings.EMBEDDING_PROVIDER.lower() == "openai"
            and settings.OPENAI_API_KEY
        ):
            try:
                os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY
                items = list(pending_embeddings.items())
                names = [k[0] for (k, _) in items]
                node_ids = [node_id for (_, node_id) in items]
                resp = litellm.embedding(model=settings.EMBEDDING_MODEL, input=names)
                data = resp.get("data") if isinstance(resp, dict) else getattr(resp, "data", None)
                if data and len(data) == len(names):
                    for i, row in enumerate(data):
                        emb = row.get("embedding") if isinstance(row, dict) else getattr(row, "embedding", None)
                        if not emb:
                            continue
                        if len(emb) != int(settings.EMBEDDING_DIMENSIONS):
                            logger.warning(
                                "[embeddings] dimension mismatch for '%s': got=%s expected=%s",
                                names[i],
                                len(emb),
                                settings.EMBEDDING_DIMENSIONS,
                            )
                            continue
                        emb_literal = "[" + ",".join(f"{float(x):.6f}" for x in emb) + "]"
                        node_id = node_ids[i]
                        cur.execute(
                            "UPDATE nodes SET embedding = %s::vector WHERE id = %s",
                            (emb_literal, node_id),
                        )
            except Exception as e:
                logger.warning("[embeddings] batch embedding failed: %s", e)
