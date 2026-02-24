"""catalog reference tables

Revision ID: 0002_catalog_reference_tables
Revises: 0001_initial_schema
Create Date: 2025-12-18

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0002_catalog_reference_tables"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS drugs (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name TEXT NOT NULL,
            synonyms TEXT[],
            created_at TIMESTAMPTZ DEFAULT NOW(),
            CONSTRAINT drugs_unique_name UNIQUE (name)
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS lab_units (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name TEXT NOT NULL,
            symbol TEXT,
            ucum_code TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            CONSTRAINT lab_units_unique_name UNIQUE (name)
        );
        """
    )

    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS lab_units_ucum_code_uq
            ON lab_units (ucum_code)
            WHERE ucum_code IS NOT NULL;
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS lab_indicators (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            code TEXT NOT NULL,
            name TEXT NOT NULL,
            default_unit_id BIGINT REFERENCES lab_units(id) ON DELETE SET NULL,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            CONSTRAINT lab_indicators_unique_code UNIQUE (code)
        );
        """
    )

    op.execute(
        """
        CREATE TABLE IF NOT EXISTS diseases (
            id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
            name TEXT NOT NULL,
            icd10_code TEXT,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            CONSTRAINT diseases_unique_name UNIQUE (name)
        );
        """
    )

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


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS literature_sources CASCADE;")
    op.execute("DROP TABLE IF EXISTS diseases CASCADE;")
    op.execute("DROP TABLE IF EXISTS lab_indicators CASCADE;")
    op.execute("DROP TABLE IF EXISTS lab_units CASCADE;")
    op.execute("DROP TABLE IF EXISTS drugs CASCADE;")
