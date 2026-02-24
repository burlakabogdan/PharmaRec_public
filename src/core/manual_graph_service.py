"""
Manual Graph Service

Handles manual entry of facts into the knowledge graph through quarantine.
"""
import logging
import uuid
from typing import Any, Callable

from fastapi import HTTPException

from src.models.schemas import ManualFactCreate, ManualFactResponse


def get_or_create_node(
    name: str,
    node_type: str,
    get_db_cursor: Callable[..., Any],
    logger: logging.Logger,
) -> int:
    """
    Get existing node by name and type, or create if doesn't exist.
    
    Returns:
        node_id (int)
    """
    with get_db_cursor(commit=True) as cur:
        # Try to get existing node
        cur.execute(
            "SELECT id FROM nodes WHERE name = %s AND type = %s",
            (name, node_type)
        )
        row = cur.fetchone()
        
        if row:
            logger.info(f"Found existing node: {name} ({node_type}) with id={row['id']}")
            return row['id']
        
        # Create new node
        cur.execute(
            """
            INSERT INTO nodes (name, type, standardized)
            VALUES (%s, %s, FALSE)
            RETURNING id
            """,
            (name, node_type)
        )
        row = cur.fetchone()
        node_id = row['id']
        logger.info(f"Created new node: {name} ({node_type}) with id={node_id}")
        return node_id


def create_manual_quarantine_fact(
    *,
    payload: ManualFactCreate,
    get_db_cursor: Callable[..., Any],
    logger: logging.Logger,
) -> ManualFactResponse:
    """
    Create a manual fact entry in the quarantine table.
    
    Also creates nodes if they don't exist and ensures document exists.
    """
    # Validate that source_doc_id references an existing document
    with get_db_cursor(commit=False) as cur:
        cur.execute(
            "SELECT id FROM documents WHERE id = %s",
            (str(payload.source_doc_id),)
        )
        if not cur.fetchone():
            # Document doesn't exist - need to create it from raw_text source
            cur.execute(
                """
                SELECT s.id, s.source_type, r.title, r.text
                FROM sources s
                JOIN sources_raw_texts r ON r.source_id = s.id
                WHERE s.id IN (
                    SELECT source_id FROM documents WHERE id = %s
                )
                """,
                (str(payload.source_doc_id),)
            )
            source_row = cur.fetchone()
            
            if not source_row:
                # Find source_id from any existing document
                # Actually, we need to check if there's a raw_text that should be linked
                # For now, let's create a placeholder document
                # Better approach: require user to select from existing documents only
                raise HTTPException(
                    status_code=400,
                    detail=f"Document with id={payload.source_doc_id} not found. "
                           "Please create the raw text document first."
                )
    
    # Get or create source and target nodes
    try:
        source_node_id = get_or_create_node(
            name=payload.source_name,
            node_type=payload.source_type,
            get_db_cursor=get_db_cursor,
            logger=logger
        )
        
        target_node_id = get_or_create_node(
            name=payload.target_name,
            node_type=payload.target_type,
            get_db_cursor=get_db_cursor,
            logger=logger
        )
    except Exception as e:
        logger.exception(f"Failed to create/get nodes: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to create nodes: {str(e)}")
    
    # Insert into quarantine
    try:
        with get_db_cursor(commit=True) as cur:
            cur.execute(
                """
                INSERT INTO quarantine (
                    source_name,
                    target_name,
                    relation,
                    original_text_chunk,
                    confidence_score,
                    reason,
                    model_used,
                    source_doc_id,
                    reviewed
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    payload.source_name,
                    payload.target_name,
                    payload.relation.value,
                    payload.original_quote,
                    payload.confidence_score,
                    payload.reason,
                    "manual_entry",
                    str(payload.source_doc_id),
                    False  # reviewed = False
                )
            )
            result = cur.fetchone()
            quarantine_id = result['id']
            
            logger.info(
                f"Created manual quarantine entry #{quarantine_id}: "
                f"{payload.source_name} -{payload.relation.value}-> {payload.target_name}"
            )
            
            return ManualFactResponse(
                status="success",
                quarantine_id=quarantine_id,
                message=f"Fact added to quarantine for review (ID: {quarantine_id})",
                source_node_id=source_node_id,
                target_node_id=target_node_id
            )
    
    except Exception as e:
        logger.exception(f"Failed to insert into quarantine: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to create quarantine entry: {str(e)}"
        )
