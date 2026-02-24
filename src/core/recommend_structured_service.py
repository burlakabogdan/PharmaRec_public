import logging
import os
import time
import uuid
from typing import Any, Callable

import litellm
from fastapi import HTTPException

from src.core.biomarker_registry import BiomarkerRegistry


def recommend_structured(
    request: Any,
    *,
    get_db_cursor: Callable[..., Any],
    get_settings: Callable[[], Any],
    normalize_candidate_drugs_evidence: Callable[[list[dict]], list[dict]],
    try_insert_execution_log: Callable[..., Any],
    logger: logging.Logger,
) -> dict:
    start = time.perf_counter()
    canonical_doc_ids: list[str] = []
    if request.doc_ids:
        canonical_doc_ids.extend([str(d) for d in request.doc_ids])
    if request.doc_id:
        canonical_doc_ids.append(str(request.doc_id))
    seen_doc_ids: set[str] = set()
    canonical_doc_ids = [d for d in canonical_doc_ids if not (d in seen_doc_ids or seen_doc_ids.add(d))]
    canonical_doc_id: str | None = canonical_doc_ids[0] if len(canonical_doc_ids) == 1 else None
    query_normalized = {
        "doc_id": canonical_doc_id,
        "doc_ids": canonical_doc_ids or None,
        "conditions": request.conditions,
        "labs": request.labs,
        "constraints": request.constraints,
        "top_k": request.top_k,
    }

    query_normalized["warnings"] = []
    query_normalized["labs_evaluated"] = []

    settings = get_settings()

    raw_scope_ids: list[str] = canonical_doc_ids

    effective_mode = (settings.PHARMAREC_RECOMMEND_DOC_SCOPE_MODE or "global").lower()
    when_missing = (settings.PHARMAREC_RECOMMEND_DOC_SCOPE_WHEN_MISSING or "global").lower()
    min_candidates = int(settings.PHARMAREC_RECOMMEND_HYBRID_MIN_CANDIDATES or 1)
    min_treats_rows = int(settings.PHARMAREC_RECOMMEND_HYBRID_MIN_TREATS_ROWS or 1)

    conditions = request.conditions or []
    top_k = int(request.top_k or 5)

    registry = BiomarkerRegistry(get_db_cursor=get_db_cursor)

    if request.labs and isinstance(request.labs, dict):
        for k, v in request.labs.items():
            if not isinstance(k, str):
                query_normalized["warnings"].append("invalid_lab_format")
                continue

            unit = None
            if isinstance(v, dict):
                if "value" not in v:
                    query_normalized["warnings"].append("invalid_lab_format")
                    continue
                try:
                    value = float(v.get("value"))
                except Exception:
                    query_normalized["warnings"].append("invalid_lab_value")
                    continue

                unit = v.get("unit")
                if unit is not None and not isinstance(unit, str):
                    query_normalized["warnings"].append("invalid_lab_unit")
                    unit = None
            else:
                try:
                    value = float(v)
                except Exception:
                    query_normalized["warnings"].append("invalid_lab_format")
                    continue

            eval_res = registry.evaluate(k, value, unit)
            warnings = list(eval_res.get("warnings") or [])
            if warnings:
                query_normalized["warnings"].extend(warnings)

            indicator = eval_res.get("indicator")
            rr = eval_res.get("reference_range")
            query_normalized["labs_evaluated"].append(
                {
                    "key": k,
                    "value": value,
                    "unit": unit,
                    "classification": eval_res.get("classification"),
                    "is_critical": bool(eval_res.get("is_critical")),
                    "warnings": warnings,
                    "indicator": (
                        {
                            "id": int(indicator.get("id")) if indicator else None,
                            "code": indicator.get("code") if indicator else None,
                            "name": indicator.get("name") if indicator else None,
                            "loinc_code": indicator.get("loinc_code") if indicator else None,
                        }
                        if indicator
                        else None
                    ),
                    "reference_range": (
                        {
                            "category": rr.get("category"),
                            "sex": rr.get("sex"),
                            "age_min_years": rr.get("age_min_years"),
                            "age_max_years": rr.get("age_max_years"),
                            "min": rr.get("min"),
                            "max": rr.get("max"),
                            "source": rr.get("source"),
                        }
                        if rr
                        else None
                    ),
                }
            )

    with get_db_cursor(commit=False) as cur:
        scope_ids: list[str] = []
        if raw_scope_ids:
            cur.execute(
                "SELECT id::text AS id FROM documents WHERE id = ANY(%s::uuid[])",
                (raw_scope_ids,),
            )
            scope_ids = [str(r["id"]) for r in cur.fetchall()]

    if effective_mode in ("doc_scoped", "hybrid") and not scope_ids:
        if when_missing == "error":
            raise HTTPException(status_code=400, detail="doc_id/doc_ids required")
        effective_mode = "global"

    def _run_retrieval(doc_scope_ids: list[str] | None):
        retrieval_debug: dict = {"conditions": []}
        candidates: dict[str, dict] = {}
        retrieval_modes: set[str] = set()
        retrieval_matched_targets_total = 0
        retrieval_treats_rows_total = 0

        with get_db_cursor(commit=False) as cur:
            for cond in conditions:
                cond_mode = "ilike"
                matched_targets: list[dict] = []
                target_ids: list[int] = []

                emb_literal: str | None = None
                if settings.EMBEDDING_PROVIDER and settings.EMBEDDING_PROVIDER.lower() == "openai" and settings.OPENAI_API_KEY:
                    os.environ["OPENAI_API_KEY"] = settings.OPENAI_API_KEY
                    try:
                        resp = litellm.embedding(model=settings.EMBEDDING_MODEL, input=[cond])
                        data = resp.get("data") if isinstance(resp, dict) else getattr(resp, "data", None)
                        if data:
                            emb = data[0].get("embedding") if isinstance(data[0], dict) else getattr(data[0], "embedding", None)
                            if emb:
                                emb_literal = "[" + ",".join(f"{float(x):.6f}" for x in emb) + "]"
                    except Exception as e:
                        logger.warning("[recommend][embeddings] failed for condition '%s': %s", cond, e)

                if emb_literal:
                    cur.execute(
                        """
                        SELECT id, name
                        FROM nodes
                        WHERE type = 'Target'
                          AND embedding IS NOT NULL
                        ORDER BY embedding <-> %s::vector
                        LIMIT 20
                        """,
                        (emb_literal,),
                    )
                    rows = cur.fetchall()
                    if rows:
                        target_ids = [int(r["id"]) for r in rows]
                        matched_targets = [{"id": int(r["id"]), "name": r["name"]} for r in rows]
                        cond_mode = "pgvector"

                treats_rows = []
                if target_ids:
                    if doc_scope_ids:
                        cur.execute(
                            """
                            SELECT
                                s.name AS source,
                                e.relation AS relation,
                                t.name AS target,
                                e.confidence_score AS confidence_score,
                                e.source_doc_id::text AS doc_id,
                                e.properties->>'quote' AS quote
                            FROM edges e
                            JOIN nodes s ON s.id = e.source_id
                            JOIN nodes t ON t.id = e.target_id
                            WHERE e.relation = 'TREATS'
                              AND t.id = ANY(%s::bigint[])
                              AND e.source_doc_id = ANY(%s::uuid[])
                            ORDER BY e.confidence_score DESC
                            LIMIT 100
                            """,
                            (target_ids, doc_scope_ids),
                        )
                    else:
                        cur.execute(
                            """
                            SELECT
                                s.name AS source,
                                e.relation AS relation,
                                t.name AS target,
                                e.confidence_score AS confidence_score,
                                e.source_doc_id::text AS doc_id,
                                e.properties->>'quote' AS quote
                            FROM edges e
                            JOIN nodes s ON s.id = e.source_id
                            JOIN nodes t ON t.id = e.target_id
                            WHERE e.relation = 'TREATS'
                              AND t.id = ANY(%s::bigint[])
                            ORDER BY e.confidence_score DESC
                            LIMIT 100
                            """,
                            (target_ids,),
                        )
                    treats_rows = cur.fetchall()
                    if not treats_rows:
                        cond_mode = "pgvector+ilike_fallback"

                if not target_ids or not treats_rows:
                    if doc_scope_ids:
                        cur.execute(
                            """
                            SELECT
                                s.name AS source,
                                e.relation AS relation,
                                t.name AS target,
                                e.confidence_score AS confidence_score,
                                e.source_doc_id::text AS doc_id,
                                e.properties->>'quote' AS quote
                            FROM edges e
                            JOIN nodes s ON s.id = e.source_id
                            JOIN nodes t ON t.id = e.target_id
                            WHERE e.relation = 'TREATS'
                              AND t.name ILIKE %s
                              AND e.source_doc_id = ANY(%s::uuid[])
                            ORDER BY e.confidence_score DESC
                            LIMIT 100
                            """,
                            (f"%{cond}%", doc_scope_ids),
                        )
                    else:
                        cur.execute(
                            """
                            SELECT
                                s.name AS source,
                                e.relation AS relation,
                                t.name AS target,
                                e.confidence_score AS confidence_score,
                                e.source_doc_id::text AS doc_id,
                                e.properties->>'quote' AS quote
                            FROM edges e
                            JOIN nodes s ON s.id = e.source_id
                            JOIN nodes t ON t.id = e.target_id
                            WHERE e.relation = 'TREATS'
                              AND t.name ILIKE %s
                            ORDER BY e.confidence_score DESC
                            LIMIT 100
                            """,
                            (f"%{cond}%",),
                        )
                    treats_rows = cur.fetchall()

                retrieval_debug["conditions"].append(
                    {
                        "query": cond,
                        "mode": cond_mode,
                        "matched_targets": matched_targets[:5],
                    }
                )

                retrieval_modes.add(cond_mode)
                retrieval_matched_targets_total += len(target_ids)
                retrieval_treats_rows_total += len(treats_rows)

                for row in treats_rows:
                    drug = row["source"]
                    if drug not in candidates:
                        candidates[drug] = {
                            "drug": drug,
                            "score": 0.0,
                            "supporting_facts": [],
                            "contraindications": [],
                        }
                    candidates[drug]["supporting_facts"].append(
                        {
                            "source": row["source"],
                            "relation": row["relation"],
                            "target": row["target"],
                            "confidence_score": float(row["confidence_score"] or 0.0),
                            "quote": row.get("quote"),
                            "doc_id": row.get("doc_id"),
                        }
                    )
                    candidates[drug]["score"] += float(row["confidence_score"] or 0.0)

            for drug, data in candidates.items():
                if doc_scope_ids:
                    cur.execute(
                        """
                        SELECT
                            s.name AS source,
                            e.relation AS relation,
                            t.name AS target,
                            e.confidence_score AS confidence_score,
                            e.source_doc_id::text AS doc_id,
                            e.properties->>'quote' AS quote
                        FROM edges e
                        JOIN nodes s ON s.id = e.source_id
                        JOIN nodes t ON t.id = e.target_id
                        WHERE e.relation = 'CONTRAINDICATED_WITH'
                          AND s.name = %s
                          AND e.source_doc_id = ANY(%s::uuid[])
                        ORDER BY e.confidence_score DESC
                        LIMIT 100
                        """,
                        (drug, doc_scope_ids),
                    )
                else:
                    cur.execute(
                        """
                        SELECT
                            s.name AS source,
                            e.relation AS relation,
                            t.name AS target,
                            e.confidence_score AS confidence_score,
                            e.source_doc_id::text AS doc_id,
                            e.properties->>'quote' AS quote
                        FROM edges e
                        JOIN nodes s ON s.id = e.source_id
                        JOIN nodes t ON t.id = e.target_id
                        WHERE e.relation = 'CONTRAINDICATED_WITH'
                          AND s.name = %s
                        ORDER BY e.confidence_score DESC
                        LIMIT 100
                        """,
                        (drug,),
                    )
                contraindication_score = 0.0
                for row in cur.fetchall():
                    data["contraindications"].append(
                        {
                            "source": row["source"],
                            "relation": row["relation"],
                            "target": row["target"],
                            "confidence_score": float(row["confidence_score"] or 0.0),
                            "quote": row.get("quote"),
                            "doc_id": row.get("doc_id"),
                        }
                    )
                    contraindication_score += float(row["confidence_score"] or 0.0)

                if doc_scope_ids:
                    cur.execute(
                        """
                        SELECT
                            source_name AS source,
                            relation AS relation,
                            target_name AS target,
                            confidence_score AS confidence_score,
                            source_doc_id::text AS doc_id,
                            original_text_chunk AS quote
                        FROM quarantine
                        WHERE relation = 'CONTRAINDICATED_WITH'
                          AND source_name = %s
                          AND source_doc_id = ANY(%s::uuid[])
                        ORDER BY confidence_score ASC
                        LIMIT 100
                        """,
                        (drug, doc_scope_ids),
                    )
                else:
                    cur.execute(
                        """
                        SELECT
                            source_name AS source,
                            relation AS relation,
                            target_name AS target,
                            confidence_score AS confidence_score,
                            source_doc_id::text AS doc_id,
                            original_text_chunk AS quote
                        FROM quarantine
                        WHERE relation = 'CONTRAINDICATED_WITH'
                          AND source_name = %s
                        ORDER BY confidence_score ASC
                        LIMIT 100
                        """,
                        (drug,),
                    )
                for row in cur.fetchall():
                    data["contraindications"].append(
                        {
                            "source": row["source"],
                            "relation": row["relation"],
                            "target": row["target"],
                            "confidence_score": float(row["confidence_score"] or 0.0),
                            "quote": row.get("quote"),
                            "doc_id": row.get("doc_id"),
                        }
                    )
                    contraindication_score += float(row["confidence_score"] or 0.0)

                data["score"] -= 2.0 * contraindication_score

        ranked = sorted(candidates.values(), key=lambda x: x["score"], reverse=True)[:top_k]
        normalize_candidate_drugs_evidence(ranked)
        return ranked, retrieval_debug, retrieval_modes, retrieval_matched_targets_total, retrieval_treats_rows_total

    retrieval_debug: dict = {"conditions": []}
    retrieval_modes: set[str] = set()
    retrieval_matched_targets_total = 0
    retrieval_treats_rows_total = 0
    fallback_used = False

    if effective_mode == "doc_scoped":
        ranked, retrieval_debug, retrieval_modes, retrieval_matched_targets_total, retrieval_treats_rows_total = _run_retrieval(scope_ids)
        retrieval_debug["doc_scope_mode"] = "doc_scoped"
        retrieval_debug["doc_scope_ids"] = scope_ids
    elif effective_mode == "hybrid":
        ranked, retrieval_debug, retrieval_modes, retrieval_matched_targets_total, retrieval_treats_rows_total = _run_retrieval(scope_ids)
        retrieval_debug["doc_scope_mode"] = "hybrid"
        retrieval_debug["doc_scope_ids"] = scope_ids
        if conditions and (len(ranked) < min_candidates or retrieval_treats_rows_total < min_treats_rows):
            fallback_used = True
            ranked, retrieval_debug2, retrieval_modes2, retrieval_matched_targets_total, retrieval_treats_rows_total = _run_retrieval(None)
            retrieval_debug2["doc_scope_mode"] = "hybrid"
            retrieval_debug2["doc_scope_ids"] = scope_ids
            retrieval_debug2["fallback_used"] = True
            retrieval_debug = retrieval_debug2
            retrieval_modes = retrieval_modes.union(retrieval_modes2)
    else:
        ranked, retrieval_debug, retrieval_modes, retrieval_matched_targets_total, retrieval_treats_rows_total = _run_retrieval(None)
        retrieval_debug["doc_scope_mode"] = "global"

    if fallback_used and isinstance(retrieval_debug, dict):
        retrieval_debug.setdefault("fallback_used", True)

    query_normalized["retrieval_debug"] = retrieval_debug

    labs_evaluated = list(query_normalized.get("labs_evaluated") or [])
    if ranked and labs_evaluated:
        gating_doc_scope_ids: list[str] | None = None
        if not fallback_used and effective_mode in ("doc_scoped", "hybrid") and scope_ids:
            gating_doc_scope_ids = scope_ids

        with get_db_cursor(commit=False) as cur:
            for cand in ranked:
                drug = cand.get("drug")
                if not drug:
                    continue

                delta_total = 0.0
                evidence_items: list[dict] = []

                for lab in labs_evaluated:
                    classification = lab.get("classification")
                    ind = lab.get("indicator") or {}
                    if not classification or not ind.get("name"):
                        continue
                    if classification not in ("HIGH", "LOW"):
                        continue

                    indicator_name = str(ind.get("name"))
                    indicator_code = str(ind.get("code") or "")
                    target_like_1 = f"%{indicator_name}%"
                    target_like_2 = f"%{indicator_code}%" if indicator_code else target_like_1

                    if gating_doc_scope_ids:
                        cur.execute(
                            """
                            SELECT
                                s.name AS source,
                                e.relation AS relation,
                                t.name AS target,
                                e.confidence_score AS confidence_score,
                                e.source_doc_id::text AS doc_id,
                                e.properties->>'quote' AS quote
                            FROM edges e
                            JOIN nodes s ON s.id = e.source_id
                            JOIN nodes t ON t.id = e.target_id
                            WHERE e.relation IN ('INCREASES', 'DECREASES')
                              AND s.name = %s
                              AND (t.name ILIKE %s OR t.name ILIKE %s)
                              AND e.source_doc_id = ANY(%s::uuid[])
                            ORDER BY e.confidence_score DESC
                            LIMIT 50
                            """,
                            (drug, target_like_1, target_like_2, gating_doc_scope_ids),
                        )
                    else:
                        cur.execute(
                            """
                            SELECT
                                s.name AS source,
                                e.relation AS relation,
                                t.name AS target,
                                e.confidence_score AS confidence_score,
                                e.source_doc_id::text AS doc_id,
                                e.properties->>'quote' AS quote
                            FROM edges e
                            JOIN nodes s ON s.id = e.source_id
                            JOIN nodes t ON t.id = e.target_id
                            WHERE e.relation IN ('INCREASES', 'DECREASES')
                              AND s.name = %s
                              AND (t.name ILIKE %s OR t.name ILIKE %s)
                            ORDER BY e.confidence_score DESC
                            LIMIT 50
                            """,
                            (drug, target_like_1, target_like_2),
                        )

                    is_critical = bool(lab.get("is_critical"))
                    weight = 3.0 if is_critical else 1.0

                    for row in cur.fetchall() or []:
                        rel = str(row.get("relation") or "").upper()
                        conf = float(row.get("confidence_score") or 0.0)

                        beneficial = (classification == "HIGH" and rel == "DECREASES") or (
                            classification == "LOW" and rel == "INCREASES"
                        )
                        harmful = (classification == "HIGH" and rel == "INCREASES") or (
                            classification == "LOW" and rel == "DECREASES"
                        )
                        if not (beneficial or harmful):
                            continue

                        sign = 1.0 if beneficial else -1.0
                        delta = sign * weight * conf
                        delta_total += delta
                        evidence_items.append(
                            {
                                "lab_key": lab.get("key"),
                                "lab_classification": classification,
                                "is_critical": is_critical,
                                "source": row.get("source"),
                                "relation": rel,
                                "target": row.get("target"),
                                "confidence_score": conf,
                                "quote": row.get("quote"),
                                "doc_id": row.get("doc_id"),
                                "delta": delta,
                            }
                        )

                if evidence_items:
                    cand["lab_gating"] = {
                        "delta": round(float(delta_total), 6),
                        "evidence": evidence_items,
                    }
                    cand["score"] = float(cand.get("score") or 0.0) + float(delta_total)

        ranked = sorted(ranked, key=lambda x: float(x.get("score") or 0.0), reverse=True)[:top_k]

    evidence_doc_ids: set[str] = set()
    for c in ranked:
        for ev in (c.get("supporting_facts", []) or []) + (c.get("contraindications", []) or []):
            if isinstance(ev, dict) and ev.get("doc_id"):
                evidence_doc_ids.add(str(ev.get("doc_id")))
        lab_gating = c.get("lab_gating") if isinstance(c, dict) else None
        if isinstance(lab_gating, dict):
            for ev in lab_gating.get("evidence", []) or []:
                if isinstance(ev, dict) and ev.get("doc_id"):
                    evidence_doc_ids.add(str(ev.get("doc_id")))

    doc_source_map: dict[str, dict] = {}
    if evidence_doc_ids:
        with get_db_cursor(commit=False) as cur:
            cur.execute(
                """
                SELECT
                    d.id::text AS doc_id,
                    s.id AS source_id,
                    s.source_type AS source_type
                FROM documents d
                JOIN sources s ON s.id = d.source_id
                WHERE d.id = ANY(%s::uuid[])
                  AND d.source_id IS NOT NULL
                """,
                (list(evidence_doc_ids),),
            )
            for row in cur.fetchall() or []:
                if row.get("doc_id") and row.get("source_id") and row.get("source_type"):
                    doc_source_map[str(row["doc_id"])] = {
                        "type": str(row["source_type"]),
                        "id": int(row["source_id"]),
                    }

    for c in ranked:
        for ev in (c.get("supporting_facts", []) or []) + (c.get("contraindications", []) or []):
            if isinstance(ev, dict) and ev.get("doc_id"):
                ev["source_document"] = doc_source_map.get(str(ev.get("doc_id")))
        lab_gating = c.get("lab_gating") if isinstance(c, dict) else None
        if isinstance(lab_gating, dict):
            for ev in lab_gating.get("evidence", []) or []:
                if isinstance(ev, dict) and ev.get("doc_id"):
                    ev["source_document"] = doc_source_map.get(str(ev.get("doc_id")))

    request_doc_id: str | None = canonical_doc_id
    if not request_doc_id:
        doc_ids: set[str] = set()
        for c in ranked:
            for ev in (c.get("supporting_facts", []) or []) + (c.get("contraindications", []) or []):
                if isinstance(ev, dict) and ev.get("doc_id"):
                    doc_ids.add(str(ev.get("doc_id")))
        if len(doc_ids) == 1:
            request_doc_id = next(iter(doc_ids))

    if request_doc_id:
        with get_db_cursor(commit=False) as cur:
            cur.execute("SELECT 1 AS ok FROM documents WHERE id = %s", (request_doc_id,))
            if not cur.fetchone():
                logger.warning("[execution_logs] doc_id not found in documents: %s", request_doc_id)
                request_doc_id = None

    try_insert_execution_log(
        request_id=str(uuid.uuid4()),
        doc_id=request_doc_id,
        endpoint="/api/v1/recommend_structured",
        operation="recommend_structured",
        model_used="recommender:v1",
        prompt_version="v1",
        models_extractor=None,
        models_critic=None,
        models_parser_fix=None,
        models_recommender="recommender:v1",
        tokens_input=None,
        tokens_output=None,
        cost_usd=None,
        pricing_source=None,
        retrieval_mode="|".join(sorted(retrieval_modes)) if retrieval_modes else None,
        retrieval_conditions=len(conditions),
        retrieval_matched_targets=retrieval_matched_targets_total,
        retrieval_treats_rows=retrieval_treats_rows_total,
        retrieval_contra_edges=sum(len(c.get("contraindications", []) or []) for c in ranked),
        execution_time_ms=int((time.perf_counter() - start) * 1000),
        request_data=query_normalized,
        response_data={"candidate_drugs": ranked},
    )

    return {
        "query_normalized": query_normalized,
        "candidate_drugs": ranked,
    }
