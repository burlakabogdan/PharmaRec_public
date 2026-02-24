"""initial schema

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2025-12-18

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS "pgcrypto";')
    op.execute('CREATE EXTENSION IF NOT EXISTS "vector";')

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS documents (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            title TEXT,
            content_raw TEXT NOT NULL,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS nodes (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            standardized BOOLEAN DEFAULT FALSE,
            standard_id TEXT,
            standard_name TEXT,
            embedding VECTOR(1536),
            created_at TIMESTAMPTZ DEFAULT NOW(),
            CONSTRAINT unique_node_name UNIQUE (name, type)
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS edges (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source_id BIGINT REFERENCES nodes(id),
            target_id BIGINT REFERENCES nodes(id),
            relation TEXT NOT NULL,
            confidence_score FLOAT NOT NULL,
            source_doc_id UUID REFERENCES documents(id),
            model_used TEXT NOT NULL,
            properties JSONB DEFAULT '{}'::jsonb,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS quarantine (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source_name TEXT,
            target_name TEXT,
            relation TEXT,
            original_text_chunk TEXT,
            confidence_score FLOAT,
            reason TEXT,
            model_used TEXT NOT NULL,
            source_doc_id UUID REFERENCES documents(id),
            reviewed BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS execution_logs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            request_id UUID DEFAULT gen_random_uuid(),
            doc_id UUID REFERENCES documents(id),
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
        """
    )


def downgrade() -> None:
    op.execute('DROP TABLE IF EXISTS execution_logs CASCADE;')
    op.execute('DROP TABLE IF EXISTS quarantine CASCADE;')
    op.execute('DROP TABLE IF EXISTS edges CASCADE;')
    op.execute('DROP TABLE IF EXISTS nodes CASCADE;')
    op.execute('DROP TABLE IF EXISTS documents CASCADE;')
