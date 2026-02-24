import logging
from fastapi import APIRouter, HTTPException, BackgroundTasks
from src.models.schemas import (
    IngestRequest,
    ReviewRequest,
    RecommendStructuredRequest,
    DrugCreate,
    DrugUpdate,
    DrugResponse,
    LabUnitCreate,
    LabUnitUpdate,
    LabUnitResponse,
    LabIndicatorCreate,
    LabIndicatorUpdate,
    LabIndicatorResponse,
    LabIndicatorReferenceRangeCreate,
    LabIndicatorReferenceRangeUpdate,
    LabIndicatorReferenceRangeResponse,
    DiseaseCreate,
    DiseaseUpdate,
    DiseaseResponse,
    SourceArticleCreate,
    SourceArticleUpdate,
    SourceArticleResponse,
    SourceRawTextCreate,
    SourceRawTextUpdate,
    SourceRawTextResponse,
    ClearDataRequest,
    ClearDataResponse,
    DashboardStatsResponse,
    GraphDataResponse,
    DocumentResponse,
    ManualFactCreate,
    ManualFactResponse,
)
from src.agents.workflow import create_graph
from src.database.connection import get_db_cursor
from src.core.config import get_settings
from src.api.evidence_normalization import normalize_candidate_drugs_evidence
from src.core.execution_logs import try_insert_execution_log
from src.core.recommend_structured_service import recommend_structured as core_recommend_structured
from src.core.ingest_service import (
    ingest_text as core_ingest_text,
    batch_ingest_unprocessed,
)
from src.core.review_service import review_quarantine as core_review_quarantine
import src.core.catalog.drugs as catalog_drugs
import src.core.catalog.labs as catalog_labs
import src.core.catalog.diseases as catalog_diseases
import src.core.catalog.sources as catalog_sources
import src.core.catalog.documents as catalog_documents
import src.core.admin_service as admin_service
import src.core.graph_service as graph_service
import src.core.manual_graph_service as manual_graph_service


logger = logging.getLogger(__name__)

router = APIRouter()
graph = create_graph()


def _try_insert_execution_log(**fields) -> None:
    try_insert_execution_log(get_db_cursor=get_db_cursor, logger=logger, **fields)


@router.post("/ingest", tags=["Ingest"])
async def ingest_text(request: IngestRequest, background_tasks: BackgroundTasks):
    return core_ingest_text(
        request=request,
        graph=graph,
        get_db_cursor=get_db_cursor,
        get_settings=get_settings,
        logger=logger,
        try_insert_execution_log=_try_insert_execution_log,
    )


@router.post("/review/{quarantine_id}", tags=["Review"])
async def review_quarantine(quarantine_id: int, request: ReviewRequest):
    return core_review_quarantine(quarantine_id=quarantine_id, request=request)


@router.post("/recommend_structured", tags=["Recommend"])
async def recommend_structured(request: RecommendStructuredRequest):
    return core_recommend_structured(
        request,
        get_db_cursor=get_db_cursor,
        get_settings=get_settings,
        normalize_candidate_drugs_evidence=normalize_candidate_drugs_evidence,
        try_insert_execution_log=_try_insert_execution_log,
        logger=logger,
    )


@router.get("/catalog/drugs", response_model=list[DrugResponse], tags=["Catalog: Drugs"])
def list_drugs(limit: int = 100, offset: int = 0):
    return catalog_drugs.list_drugs(get_db_cursor=get_db_cursor, limit=limit, offset=offset)


@router.get("/catalog/drugs/{drug_id}", response_model=DrugResponse, tags=["Catalog: Drugs"])
def get_drug(drug_id: int):
    return catalog_drugs.get_drug(get_db_cursor=get_db_cursor, drug_id=drug_id)


@router.post("/catalog/drugs", response_model=DrugResponse, tags=["Catalog: Drugs"])
def create_drug(payload: DrugCreate):
    return catalog_drugs.create_drug(get_db_cursor=get_db_cursor, payload=payload)


@router.put("/catalog/drugs/{drug_id}", response_model=DrugResponse, tags=["Catalog: Drugs"])
def update_drug(drug_id: int, payload: DrugUpdate):
    return catalog_drugs.update_drug(get_db_cursor=get_db_cursor, drug_id=drug_id, payload=payload)


@router.delete("/catalog/drugs/{drug_id}", tags=["Catalog: Drugs"])
def delete_drug(drug_id: int):
    return catalog_drugs.delete_drug(get_db_cursor=get_db_cursor, drug_id=drug_id)


@router.get("/catalog/lab_units", response_model=list[LabUnitResponse], tags=["Catalog: Labs"])
def list_lab_units(limit: int = 100, offset: int = 0):
    return catalog_labs.list_lab_units(get_db_cursor=get_db_cursor, limit=limit, offset=offset)


@router.get("/catalog/lab_units/{unit_id}", response_model=LabUnitResponse, tags=["Catalog: Labs"])
def get_lab_unit(unit_id: int):
    return catalog_labs.get_lab_unit(get_db_cursor=get_db_cursor, unit_id=unit_id)


@router.post("/catalog/lab_units", response_model=LabUnitResponse, tags=["Catalog: Labs"])
def create_lab_unit(payload: LabUnitCreate):
    return catalog_labs.create_lab_unit(get_db_cursor=get_db_cursor, payload=payload)


@router.put("/catalog/lab_units/{unit_id}", response_model=LabUnitResponse, tags=["Catalog: Labs"])
def update_lab_unit(unit_id: int, payload: LabUnitUpdate):
    return catalog_labs.update_lab_unit(get_db_cursor=get_db_cursor, unit_id=unit_id, payload=payload)


@router.delete("/catalog/lab_units/{unit_id}", tags=["Catalog: Labs"])
def delete_lab_unit(unit_id: int):
    return catalog_labs.delete_lab_unit(get_db_cursor=get_db_cursor, unit_id=unit_id)


@router.get("/catalog/lab_indicators", response_model=list[LabIndicatorResponse], tags=["Catalog: Labs"])
def list_lab_indicators(limit: int = 100, offset: int = 0):
    return catalog_labs.list_lab_indicators(get_db_cursor=get_db_cursor, limit=limit, offset=offset)


@router.get("/catalog/lab_indicators/{indicator_id}", response_model=LabIndicatorResponse, tags=["Catalog: Labs"])
def get_lab_indicator(indicator_id: int):
    return catalog_labs.get_lab_indicator(get_db_cursor=get_db_cursor, indicator_id=indicator_id)


@router.post("/catalog/lab_indicators", response_model=LabIndicatorResponse, tags=["Catalog: Labs"])
def create_lab_indicator(payload: LabIndicatorCreate):
    return catalog_labs.create_lab_indicator(get_db_cursor=get_db_cursor, payload=payload)


@router.put("/catalog/lab_indicators/{indicator_id}", response_model=LabIndicatorResponse, tags=["Catalog: Labs"])
def update_lab_indicator(indicator_id: int, payload: LabIndicatorUpdate):
    return catalog_labs.update_lab_indicator(get_db_cursor=get_db_cursor, indicator_id=indicator_id, payload=payload)


@router.delete("/catalog/lab_indicators/{indicator_id}", tags=["Catalog: Labs"])
def delete_lab_indicator(indicator_id: int):
    return catalog_labs.delete_lab_indicator(get_db_cursor=get_db_cursor, indicator_id=indicator_id)


@router.get(
    "/catalog/lab_indicators/{indicator_id}/reference_ranges",
    response_model=list[LabIndicatorReferenceRangeResponse],
    tags=["Catalog: Labs"],
)
def list_lab_indicator_reference_ranges(indicator_id: int, limit: int = 100, offset: int = 0):
    return catalog_labs.list_lab_indicator_reference_ranges(
        get_db_cursor=get_db_cursor,
        indicator_id=indicator_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/catalog/lab_indicators/{indicator_id}/reference_ranges",
    response_model=LabIndicatorReferenceRangeResponse,
    tags=["Catalog: Labs"],
)
def create_lab_indicator_reference_range(indicator_id: int, payload: LabIndicatorReferenceRangeCreate):
    return catalog_labs.create_lab_indicator_reference_range(
        get_db_cursor=get_db_cursor,
        indicator_id=indicator_id,
        payload=payload,
    )


@router.put(
    "/catalog/lab_indicators/{indicator_id}/reference_ranges/{range_id}",
    response_model=LabIndicatorReferenceRangeResponse,
    tags=["Catalog: Labs"],
)
def update_lab_indicator_reference_range(
    indicator_id: int,
    range_id: int,
    payload: LabIndicatorReferenceRangeUpdate,
):
    return catalog_labs.update_lab_indicator_reference_range(
        get_db_cursor=get_db_cursor,
        indicator_id=indicator_id,
        range_id=range_id,
        payload=payload,
    )


@router.delete(
    "/catalog/lab_indicators/{indicator_id}/reference_ranges/{range_id}",
    tags=["Catalog: Labs"],
)
def delete_lab_indicator_reference_range(indicator_id: int, range_id: int):
    return catalog_labs.delete_lab_indicator_reference_range(
        get_db_cursor=get_db_cursor,
        indicator_id=indicator_id,
        range_id=range_id,
    )


@router.get("/catalog/diseases", response_model=list[DiseaseResponse], tags=["Catalog: Diseases"])
def list_diseases(limit: int = 100, offset: int = 0):
    return catalog_diseases.list_diseases(get_db_cursor=get_db_cursor, limit=limit, offset=offset)


@router.get("/catalog/diseases/{disease_id}", response_model=DiseaseResponse, tags=["Catalog: Diseases"])
def get_disease(disease_id: int):
    return catalog_diseases.get_disease(get_db_cursor=get_db_cursor, disease_id=disease_id)


@router.post("/catalog/diseases", response_model=DiseaseResponse, tags=["Catalog: Diseases"])
def create_disease(payload: DiseaseCreate):
    return catalog_diseases.create_disease(get_db_cursor=get_db_cursor, payload=payload)


@router.put("/catalog/diseases/{disease_id}", response_model=DiseaseResponse, tags=["Catalog: Diseases"])
def update_disease(disease_id: int, payload: DiseaseUpdate):
    return catalog_diseases.update_disease(get_db_cursor=get_db_cursor, disease_id=disease_id, payload=payload)


@router.delete("/catalog/diseases/{disease_id}", tags=["Catalog: Diseases"])
def delete_disease(disease_id: int):
    return catalog_diseases.delete_disease(get_db_cursor=get_db_cursor, disease_id=disease_id)


@router.get("/catalog/sources_articles", response_model=list[SourceArticleResponse], tags=["Catalog: Sources"])
def list_sources_articles(limit: int = 100, offset: int = 0):
    return catalog_sources.list_sources_articles(get_db_cursor=get_db_cursor, limit=limit, offset=offset)


@router.get("/catalog/sources_articles/{source_id}", response_model=SourceArticleResponse, tags=["Catalog: Sources"])
def get_source_article(source_id: int):
    return catalog_sources.get_source_article(get_db_cursor=get_db_cursor, source_id=source_id)


@router.post("/catalog/sources_articles", response_model=SourceArticleResponse, tags=["Catalog: Sources"])
def create_source_article(payload: SourceArticleCreate):
    return catalog_sources.create_source_article(get_db_cursor=get_db_cursor, payload=payload)


@router.put("/catalog/sources_articles/{source_id}", response_model=SourceArticleResponse, tags=["Catalog: Sources"])
def update_source_article(source_id: int, payload: SourceArticleUpdate):
    return catalog_sources.update_source_article(get_db_cursor=get_db_cursor, source_id=source_id, payload=payload)


@router.delete("/catalog/sources_articles/{source_id}", tags=["Catalog: Sources"])
def delete_source_article(source_id: int):
    return catalog_sources.delete_source_article(get_db_cursor=get_db_cursor, source_id=source_id)


@router.get("/catalog/sources_raw_texts", response_model=list[SourceRawTextResponse], tags=["Catalog: Sources"])
def list_sources_raw_texts(limit: int = 100, offset: int = 0):
    return catalog_sources.list_sources_raw_texts(get_db_cursor=get_db_cursor, limit=limit, offset=offset)


@router.get("/catalog/sources_raw_texts/{source_id}", response_model=SourceRawTextResponse, tags=["Catalog: Sources"])
def get_source_raw_text(source_id: int):
    return catalog_sources.get_source_raw_text(get_db_cursor=get_db_cursor, source_id=source_id)


@router.post("/catalog/sources_raw_texts", response_model=SourceRawTextResponse, tags=["Catalog: Sources"])
def create_source_raw_text(payload: SourceRawTextCreate):
    return catalog_sources.create_source_raw_text(get_db_cursor=get_db_cursor, payload=payload)


@router.put("/catalog/sources_raw_texts/{source_id}", response_model=SourceRawTextResponse, tags=["Catalog: Sources"])
def update_source_raw_text(source_id: int, payload: SourceRawTextUpdate):
    return catalog_sources.update_source_raw_text(get_db_cursor=get_db_cursor, source_id=source_id, payload=payload)


@router.delete("/catalog/sources_raw_texts/{source_id}", tags=["Catalog: Sources"])
def delete_source_raw_text(source_id: int):
    return catalog_sources.delete_source_raw_text(get_db_cursor=get_db_cursor, source_id=source_id)


@router.post("/admin/clear-data", response_model=ClearDataResponse, tags=["Admin"])
def clear_data(request: ClearDataRequest):
    return admin_service.clear_database_data(request=request, get_db_cursor=get_db_cursor)


@router.get("/admin/stats", response_model=DashboardStatsResponse, tags=["Admin"])
def get_dashboard_stats():
    with get_db_cursor() as cur:
        return admin_service.get_dashboard_stats(cur)


@router.post("/admin/ingest-pending", tags=["Admin"])
def ingest_pending():
    return batch_ingest_unprocessed(
        graph=graph,
        get_db_cursor=get_db_cursor,
        get_settings=get_settings,
        logger=logger,
        try_insert_execution_log=_try_insert_execution_log,
    )


@router.get("/documents", response_model=list[DocumentResponse], tags=["Documents"])
def list_documents(limit: int = 100, offset: int = 0):
    return catalog_documents.list_documents(get_db_cursor=get_db_cursor, limit=limit, offset=offset)


@router.get("/graph/data", response_model=GraphDataResponse, tags=["Graph"])
def get_graph_data():
    return graph_service.get_graph_data(get_db_cursor=get_db_cursor)


@router.post("/graph/facts/manual", response_model=ManualFactResponse, tags=["Graph"])
def create_manual_fact(payload: ManualFactCreate):
    """
    Create a manual fact entry that goes to quarantine for review.
    
    Requires:
    - source_doc_id: UUID of an existing raw_text document
    - confidence_score: User-specified confidence (0.0-1.0)
    - original_quote: Text chunk from the document
    
    Creates nodes automatically if they don't exist.
    """
    return manual_graph_service.create_manual_quarantine_fact(
        payload=payload,
        get_db_cursor=get_db_cursor,
        logger=logger
    )
