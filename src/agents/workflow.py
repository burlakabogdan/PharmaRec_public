from typing import TypedDict, List, Optional
from langgraph.graph import StateGraph, END

from src.agents.nodes import extractor_node, ontology_node, critic_node
from src.models.schemas import MedicalFact

class GraphState(TypedDict):
    text: str
    model_override: Optional[str]
    extracted_facts: List[MedicalFact]
    standardized_facts: List[MedicalFact]
    raw_facts: List[dict]
    valid_facts: List[dict]
    quarantine_facts: List[dict]
    known_facts: List[dict]  # NEW: For multi-hop reasoning within case
    model_used: str

def create_graph():
    workflow = StateGraph(GraphState)

    # Add nodes
    workflow.add_node("extractor", extractor_node)
    workflow.add_node("ontology", ontology_node)
    workflow.add_node("critic", critic_node)

    # Add edges
    workflow.add_edge("extractor", "ontology")
    workflow.add_edge("ontology", "critic")
    workflow.add_edge("critic", END)

    # Set entry point
    workflow.set_entry_point("extractor")

    return workflow.compile()
