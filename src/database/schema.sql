-- 1. DOCUMENTS
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT,
    content_raw TEXT NOT NULL,
    source_id BIGINT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 2. NODES
CREATE TABLE IF NOT EXISTS nodes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL,                    -- "Drug", "Biomarker", "Condition"

    -- Ontology
    standardized BOOLEAN DEFAULT FALSE,
    standard_id TEXT,                      -- "RxNorm:...", "LOINC:..."
    standard_name TEXT,

    embedding VECTOR(1536),                -- text-embedding-3-small
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT unique_node_name UNIQUE (name, type)
);

-- 3. EDGES
CREATE TABLE IF NOT EXISTS edges (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_id BIGINT REFERENCES nodes(id),
    target_id BIGINT REFERENCES nodes(id),
    relation TEXT NOT NULL,                -- "DECREASES", "INCREASES", "CONTRAINDICATED"

    confidence_score FLOAT NOT NULL,
    source_doc_id UUID REFERENCES documents(id) ON DELETE CASCADE,

    -- Analytics
    model_used TEXT NOT NULL,              -- "gpt-4o", "claude-3-5-sonnet"

    properties JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 4. QUARANTINE
CREATE TABLE IF NOT EXISTS quarantine (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_name TEXT,
    target_name TEXT,
    relation TEXT,
    original_text_chunk TEXT,
    confidence_score FLOAT,
    reason TEXT,
    model_used TEXT NOT NULL,
    source_doc_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    reviewed BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 5. EXECUTION_LOGS
CREATE TABLE IF NOT EXISTS execution_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id UUID DEFAULT gen_random_uuid(),
    doc_id UUID REFERENCES documents(id) ON DELETE CASCADE,

    endpoint TEXT,
    operation TEXT,

    model_used TEXT NOT NULL,
    prompt_version TEXT NOT NULL,

    models_extractor TEXT,
    models_critic TEXT,
    models_parser_fix TEXT,
    models_recommender TEXT,

    tokens_input INT,
    tokens_output INT,
    cost_usd FLOAT,
    pricing_source TEXT,

    retrieval_mode TEXT,
    retrieval_conditions INT,
    retrieval_matched_targets INT,
    retrieval_treats_rows INT,
    retrieval_contra_edges INT,

    execution_time_ms INT,

    created_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS request_id UUID DEFAULT gen_random_uuid();
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS endpoint TEXT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS operation TEXT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS models_extractor TEXT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS models_critic TEXT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS models_parser_fix TEXT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS models_recommender TEXT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS pricing_source TEXT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS retrieval_mode TEXT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS retrieval_conditions INT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS retrieval_matched_targets INT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS retrieval_treats_rows INT;
ALTER TABLE execution_logs ADD COLUMN IF NOT EXISTS retrieval_contra_edges INT;

-- 6. CATALOGS (REFERENCE TABLES)
CREATE TABLE IF NOT EXISTS drugs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL,
    synonyms TEXT[],
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT drugs_unique_name UNIQUE (name)
);

CREATE TABLE IF NOT EXISTS lab_units (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL,
    symbol TEXT,
    ucum_code TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT lab_units_unique_name UNIQUE (name)
);

CREATE UNIQUE INDEX IF NOT EXISTS lab_units_ucum_code_uq
    ON lab_units (ucum_code)
    WHERE ucum_code IS NOT NULL;

CREATE TABLE IF NOT EXISTS lab_indicators (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code TEXT NOT NULL,
    name TEXT NOT NULL,
    default_unit_id BIGINT REFERENCES lab_units(id) ON DELETE SET NULL,
    loinc_code TEXT,
    synonyms TEXT[],
    description TEXT,
    critical_low FLOAT,
    critical_high FLOAT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT lab_indicators_unique_code UNIQUE (code)
);

CREATE UNIQUE INDEX IF NOT EXISTS lab_indicators_loinc_code_uq
    ON lab_indicators (loinc_code)
    WHERE loinc_code IS NOT NULL;

CREATE TABLE IF NOT EXISTS lab_indicator_reference_ranges (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    indicator_id BIGINT NOT NULL REFERENCES lab_indicators(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    sex TEXT NOT NULL,
    age_min_years FLOAT,
    age_max_years FLOAT,
    min FLOAT,
    max FLOAT,
    source TEXT
);

CREATE INDEX IF NOT EXISTS lab_indicator_reference_ranges_indicator_id_idx
    ON lab_indicator_reference_ranges (indicator_id);

CREATE TABLE IF NOT EXISTS diseases (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL,
    icd10_code TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT diseases_unique_name UNIQUE (name)
);

CREATE TABLE IF NOT EXISTS sources (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_type TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sources_articles (
    source_id BIGINT PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    authors TEXT,
    doi TEXT,
    journal TEXT,
    year INT,
    pages TEXT,
    article_text TEXT,
    pdf_url TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS sources_articles_doi_uq
    ON sources_articles (doi)
    WHERE doi IS NOT NULL;

CREATE TABLE IF NOT EXISTS sources_raw_texts (
    source_id BIGINT PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    text TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS documents_source_id_uq
    ON documents (source_id)
    WHERE source_id IS NOT NULL;

ALTER TABLE documents
    DROP CONSTRAINT IF EXISTS documents_source_id_fkey;

ALTER TABLE documents
    ADD CONSTRAINT documents_source_id_fkey
    FOREIGN KEY (source_id)
    REFERENCES sources(id)
    ON DELETE CASCADE;

ALTER TABLE edges
    DROP CONSTRAINT IF EXISTS edges_source_doc_id_fkey;

ALTER TABLE edges
    ADD CONSTRAINT edges_source_doc_id_fkey
    FOREIGN KEY (source_doc_id)
    REFERENCES documents(id)
    ON DELETE CASCADE;

ALTER TABLE quarantine
    DROP CONSTRAINT IF EXISTS quarantine_source_doc_id_fkey;

ALTER TABLE quarantine
    ADD CONSTRAINT quarantine_source_doc_id_fkey
    FOREIGN KEY (source_doc_id)
    REFERENCES documents(id)
    ON DELETE CASCADE;

ALTER TABLE execution_logs
    DROP CONSTRAINT IF EXISTS execution_logs_doc_id_fkey;

ALTER TABLE execution_logs
    ADD CONSTRAINT execution_logs_doc_id_fkey
    FOREIGN KEY (doc_id)
    REFERENCES documents(id)
    ON DELETE CASCADE;
