import logging
from typing import Dict, List, Any
from src.models.schemas import GraphDataResponse, GraphNode, GraphEdge

logger = logging.getLogger(__name__)

def get_graph_data(get_db_cursor) -> GraphDataResponse:
    """
    Fetches all nodes and edges from the database to build the graph visualization.
    """
    nodes = []
    edges = []

    try:
        with get_db_cursor() as cur:
            # 1. Fetch nodes
            cur.execute("""
                SELECT id, name, type, standard_name
                FROM nodes
                ORDER BY id ASC
            """)
            rows = cur.fetchall()
            for row in rows:
                nodes.append(GraphNode(
                    id=row["id"],
                    name=row["name"],
                    type=row["type"],
                    standard_name=row["standard_name"]
                ))

            # 2. Fetch edges
            cur.execute("""
                SELECT id, source_id, target_id, relation, confidence_score
                FROM edges
                ORDER BY id ASC
            """)
            rows = cur.fetchall()
            for row in rows:
                edges.append(GraphEdge(
                    id=row["id"],
                    source=row["source_id"],
                    target=row["target_id"],
                    relation=row["relation"],
                    confidence_score=row["confidence_score"]
                ))

    except Exception as e:
        logger.error(f"Error fetching graph data: {e}")
        # Return empty graph on error instead of breaking the UI
        return GraphDataResponse(nodes=[], edges=[])

    return GraphDataResponse(nodes=nodes, edges=edges)
