# PharmaRec

PharmaRec is a LangGraph-based ingestion pipeline for extracting structured medical facts (triplets) from text and validating them with a critic node. The project includes a benchmarking/evaluation harness on a golden dataset and a reproducible cost/token tracking system split by pipeline roles (extractor / critic).

## Key features

- LangGraph pipeline:
  - Extraction node (LLM → structured facts via Pydantic parsing)
  - Ontology node (stub for normalization / mapping)
  - Critic node (validates logic + assigns confidence / quarantines low-confidence facts)

## Quick start (Windows / PowerShell)

### 1) Setup

```powershell
python -m venv venv
venv\Scripts\pip.exe install -r requirements.txt
```

### 2) Configure env

Copy `.env.example` → `.env` and set:

- Database connection
- API keys (OpenAI/Anthropic/Google/Groq as needed)

Important: never commit `.env` (contains secrets).

### 3) Run API

```powershell
venv\Scripts\python.exe -m uvicorn src.main:app --reload
```

## V1 API smoke & DB verification

### DB migrations

Apply all migrations (creates/updates tables including catalog reference tables):

```powershell
venv\Scripts\python.exe -m alembic upgrade head
```

Quick DB connectivity + table list:

```powershell
venv\Scripts\python.exe scripts\db_smoke_test.py
```

### API endpoints (V1)

Base URL:

- Local: `http://127.0.0.1:8000`

API docs:

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`

Health:

- `GET /health`

```powershell
curl http://127.0.0.1:8000/health
```

## Full API cycle (article reproducible)
1. load documents
```python
python scripts\etl_loader_documents.py
```
2. load dictionaries
```python
python scripts\etl_loader_dictionaries.py
```
3. create embeddings
```python
python scripts\etl_loader_embeddings.py
```

4. The extraction experiments
- Direct LLM
```python
python evaluation\run_exp_direct_llm.py
```
- Multiagent LLM
```python
python evaluation\run_exp_agent.py
```

5. RAG VS GraphRAG
```python
python evaluation\run_exp_rag_vs_graphrag.py
```

6. All results will be in *results* folder
The *results* folder contain:
- folder with models and results
- *data-for-article* a folder containing data and statistics related to the article, along with scripts and additional information.

### Clear DB data (optional):

- `scripts\db_clear_data.py` clears data using `DATABASE_URL` from `.env`.
- Default mode (`--mode graph`) clears only runtime ingest/graph tables (`documents`, `nodes`, `edges`, `quarantine`, `execution_logs`).
- Use `--mode full` to also clear catalog tables (`drugs`, `lab_*`, `diseases`, `sources_*`).

```powershell
# Dry-run (prints SQL, does not modify DB)
venv\Scripts\python.exe scripts\db_clear_data.py --dry-run

# Clear runtime ingest/graph data (will ask to type CLEAR)
venv\Scripts\python.exe scripts\db_clear_data.py --mode graph

# Full wipe including catalog tables (will ask to type WIPE)
venv\Scripts\python.exe scripts\db_clear_data.py --mode full