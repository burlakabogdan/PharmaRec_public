from fastapi import FastAPI
from src.api.routes import router as api_router
from dotenv import load_dotenv
from src.core.logging_config import setup_logging

load_dotenv()
setup_logging()

OPENAPI_TAGS = [
    {"name": "Health"},
    {"name": "Ingest"},
    {"name": "Recommend"},
    {"name": "Review"},
    {"name": "Catalog: Drugs"},
    {"name": "Catalog: Labs"},
    {"name": "Catalog: Diseases"},
    {"name": "Catalog: Sources"},
    {"name": "Admin"},
]

app = FastAPI(
    title="PharmaRec GraphRAG API",
    description="Automated medical knowledge graph construction service.",
    version="1.0.0",
    openapi_tags=OPENAPI_TAGS,
)

app.include_router(api_router, prefix="/api/v1")

@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok"}
