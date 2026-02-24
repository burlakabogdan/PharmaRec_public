from datetime import datetime
from typing import List, Optional, Literal, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field

from src.core.ontology import EvidenceType, Frequency, IntensityLevel, RelationType


class SourceDocumentRef(BaseModel):
    type: str
    id: int


class MedicalFact(BaseModel):
    source: str = Field(description="Entity name (Drug/Condition)")
    relation: RelationType = Field(description="Relation from canonical ontology")
    target: str = Field(description="Entity name (Biomarker/Condition)")
    context: str = Field(default="", description="Conditions like 'GFR < 30' or dosing notes; can be empty string")
    quantitative_value: Optional[str] = Field(
        default=None,
        description="Minimal verbatim numeric fragment with comparator if present (e.g. 'eGFR < 25 mL/min/1.73 m2')",
    )
    intensity: IntensityLevel = Field(default=IntensityLevel.UNKNOWN, description="Normalized intensity")
    frequency: Frequency = Field(default=Frequency.UNKNOWN, description="Normalized frequency")
    evidence_level: EvidenceType = Field(default=EvidenceType.UNKNOWN, description="Inferred evidence type")
    original_quote: str = Field(description="Exact quote from text proving this fact")


class ExtractionResult(BaseModel):
    facts: List[MedicalFact]


class ReviewRequest(BaseModel):
    decision: str = Field(..., pattern="^(APPROVE|REJECT)$")
    correction: Optional[dict] = None


class IngestRequest(BaseModel):
    text: Optional[str] = None
    source: Optional[SourceDocumentRef] = None
    metadata: dict = Field(default_factory=dict)
    model_override: Optional[
        Literal["openai", "anthropic", "google", "groq"]
    ] = None


class RecommendStructuredRequest(BaseModel):
    doc_id: Optional[UUID] = None
    doc_ids: Optional[List[UUID]] = None
    conditions: List[str] = Field(default_factory=list)
    labs: Dict[str, Any] = Field(default_factory=dict)
    constraints: Dict[str, Any] = Field(default_factory=dict)
    top_k: int = 5


class EvidenceItem(BaseModel):
    source: str
    relation: str
    target: str
    confidence_score: float
    quote: Optional[str] = None
    doc_id: Optional[str] = None
    source_document: Optional[SourceDocumentRef] = None


class CandidateDrug(BaseModel):
    drug: str
    score: float
    supporting_facts: List[EvidenceItem] = Field(default_factory=list)
    contraindications: List[EvidenceItem] = Field(default_factory=list)


class RecommendStructuredResponse(BaseModel):
    query_normalized: Dict[str, Any]
    candidate_drugs: List[CandidateDrug] = Field(default_factory=list)


class DrugCreate(BaseModel):
    name: str
    synonyms: Optional[List[str]] = None


class DrugUpdate(BaseModel):
    name: Optional[str] = None
    synonyms: Optional[List[str]] = None


class DrugResponse(BaseModel):
    id: int
    name: str
    synonyms: Optional[List[str]] = None
    created_at: datetime


class LabUnitCreate(BaseModel):
    name: str
    symbol: Optional[str] = None
    ucum_code: Optional[str] = None


class LabUnitUpdate(BaseModel):
    name: Optional[str] = None
    symbol: Optional[str] = None
    ucum_code: Optional[str] = None


class LabUnitResponse(BaseModel):
    id: int
    name: str
    symbol: Optional[str] = None
    ucum_code: Optional[str] = None
    created_at: datetime


class LabIndicatorCreate(BaseModel):
    code: str
    name: str
    default_unit_id: Optional[int] = None
    loinc_code: Optional[str] = None
    synonyms: Optional[List[str]] = None
    description: Optional[str] = None
    critical_low: Optional[float] = None
    critical_high: Optional[float] = None


class LabIndicatorUpdate(BaseModel):
    code: Optional[str] = None
    name: Optional[str] = None
    default_unit_id: Optional[int] = None
    loinc_code: Optional[str] = None
    synonyms: Optional[List[str]] = None
    description: Optional[str] = None
    critical_low: Optional[float] = None
    critical_high: Optional[float] = None


class LabIndicatorResponse(BaseModel):
    id: int
    code: str
    name: str
    default_unit_id: Optional[int] = None
    loinc_code: Optional[str] = None
    synonyms: Optional[List[str]] = None
    description: Optional[str] = None
    critical_low: Optional[float] = None
    critical_high: Optional[float] = None
    created_at: datetime


class LabIndicatorReferenceRangeCreate(BaseModel):
    category: str
    sex: Literal["MALE", "FEMALE", "BOTH"]
    age_min_years: Optional[float] = None
    age_max_years: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    source: Optional[str] = None


class LabIndicatorReferenceRangeUpdate(BaseModel):
    category: Optional[str] = None
    sex: Optional[Literal["MALE", "FEMALE", "BOTH"]] = None
    age_min_years: Optional[float] = None
    age_max_years: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    source: Optional[str] = None


class LabIndicatorReferenceRangeResponse(BaseModel):
    id: int
    indicator_id: int
    category: str
    sex: str
    age_min_years: Optional[float] = None
    age_max_years: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    source: Optional[str] = None


class DiseaseCreate(BaseModel):
    name: str
    icd10_code: Optional[str] = None


class DiseaseUpdate(BaseModel):
    name: Optional[str] = None
    icd10_code: Optional[str] = None


class DiseaseResponse(BaseModel):
    id: int
    name: str
    icd10_code: Optional[str] = None
    created_at: datetime


class SourceRef(BaseModel):
    type: str
    id: int


class SourceArticleCreate(BaseModel):
    title: str
    authors: Optional[str] = None
    doi: Optional[str] = None
    journal: Optional[str] = None
    year: Optional[int] = None
    pages: Optional[str] = None
    article_text: Optional[str] = None
    pdf_url: Optional[str] = None


class SourceArticleUpdate(BaseModel):
    title: Optional[str] = None
    authors: Optional[str] = None
    doi: Optional[str] = None
    journal: Optional[str] = None
    year: Optional[int] = None
    pages: Optional[str] = None
    article_text: Optional[str] = None
    pdf_url: Optional[str] = None


class SourceArticleResponse(BaseModel):
    source: SourceRef
    created_at: datetime
    updated_at: datetime
    title: str
    authors: Optional[str] = None
    doi: Optional[str] = None
    journal: Optional[str] = None
    year: Optional[int] = None
    pages: Optional[str] = None
    article_text: Optional[str] = None
    pdf_url: Optional[str] = None
    ingested: Optional[bool] = None


class SourceRawTextCreate(BaseModel):
    title: str
    text: str


class SourceRawTextUpdate(BaseModel):
    title: Optional[str] = None
    text: Optional[str] = None


class SourceRawTextResponse(BaseModel):
    source: SourceRef
    created_at: datetime
    updated_at: datetime
    title: str
    text: str
    ingested: Optional[bool] = None


class ClearDataRequest(BaseModel):
    mode: Literal["graph", "full"]


class ClearDataResponse(BaseModel):
    status: str
    message: str
    counts_before: Dict[str, Optional[int]]
    counts_after: Dict[str, Optional[int]]


class ExecutionLogResponse(BaseModel):
    id: UUID
    endpoint: Optional[str] = None
    operation: Optional[str] = None
    model_used: str
    execution_time_ms: Optional[int] = None
    cost_usd: Optional[float] = None
    request_data: Optional[Dict[str, Any]] = None
    response_data: Optional[Dict[str, Any]] = None
    created_at: datetime


class DashboardStatsResponse(BaseModel):
    total_drugs: int
    total_labs: int
    pending_reviews: int
    documents_ingested: int
    recent_activity: List[ExecutionLogResponse]

class GraphNode(BaseModel):
    id: int
    name: str
    type: str
    standard_name: Optional[str] = None


class GraphEdge(BaseModel):
    id: int
    source: int = Field(..., description="ID of the source node")
    target: int = Field(..., description="ID of the target node")
    relation: str
    confidence_score: float


class GraphDataResponse(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]


# Manual Graph Entry Schemas
class ManualFactCreate(BaseModel):
    """Schema for creating a manual fact entry that goes to quarantine"""
    source_name: str = Field(..., description="Name of the source entity")
    source_type: Literal["Drug", "Biomarker", "Condition"] = Field(..., description="Type of source entity")
    target_name: str = Field(..., description="Name of the target entity")
    target_type: Literal["Drug", "Biomarker", "Condition"] = Field(..., description="Type of target entity")
    relation: RelationType = Field(..., description="Relation type from ontology")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="User-specified confidence score (0.0-1.0)")
    source_doc_id: UUID = Field(..., description="UUID of the raw_text document this fact is extracted from")
    original_quote: str = Field(..., description="Required text chunk/quote from the document")
    intensity: Optional[IntensityLevel] = Field(default=IntensityLevel.UNKNOWN, description="Intensity level")
    frequency: Optional[Frequency] = Field(default=Frequency.UNKNOWN, description="Frequency")
    evidence_level: Optional[EvidenceType] = Field(default=EvidenceType.UNKNOWN, description="Evidence type")
    context: Optional[str] = Field(default=None, description="Additional context like 'GFR < 30'")
    quantitative_value: Optional[str] = Field(default=None, description="Quantitative value if applicable")
    reason: Optional[str] = Field(default="Manual entry", description="Reason for quarantine entry")


class ManualFactResponse(BaseModel):
    """Response after creating a manual fact"""
    status: str
    quarantine_id: int
    message: str
    source_node_id: Optional[int] = None
    target_node_id: Optional[int] = None


class DocumentResponse(BaseModel):
    id: str  # UUID as string
    title: Optional[str]
    source_id: Optional[int]
    created_at: Optional[str]
    source_type: str
    source_title: Optional[str]
    source_authors: Optional[str]
    source_journal: Optional[str]
    source_year: Optional[int]
