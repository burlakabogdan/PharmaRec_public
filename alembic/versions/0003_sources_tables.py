"""sources tables (articles + raw texts)

Revision ID: 0003_sources_tables
Revises: 0002_catalog_reference_tables
Create Date: 2025-12-18

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0003_sources_tables"
down_revision = "0002_catalog_reference_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS sources (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source_type TEXT NOT NULL,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW()
        );
        """
    )

    op.execute(
        """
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
        """
    )

    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS sources_articles_doi_uq
            ON sources_articles (doi)
            WHERE doi IS NOT NULL;
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS sources_raw_texts (
            source_id BIGINT PRIMARY KEY REFERENCES sources(id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            text TEXT NOT NULL
        );
        """
    )

    op.execute("DROP TABLE IF EXISTS literature_sources CASCADE;")


def downgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS literature_sources (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            source_type TEXT NOT NULL,
            added_at TIMESTAMPTZ DEFAULT NOW(),

            title TEXT,
            authors TEXT,
            doi TEXT,
            journal TEXT,
            year INT,
            pages TEXT,
            article_text TEXT,
            pdf_url TEXT,

            text_for_analysis TEXT,

            CONSTRAINT literature_sources_source_type_chk CHECK (source_type IN ('article', 'plain_text'))
        );
        """
    )

    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS literature_sources_doi_uq
            ON literature_sources (doi)
            WHERE doi IS NOT NULL;
        """
    )

    op.execute("DROP TABLE IF EXISTS sources_raw_texts CASCADE;")
    op.execute("DROP TABLE IF EXISTS sources_articles CASCADE;")
    op.execute("DROP TABLE IF EXISTS sources CASCADE;")
