"""biomarker registry tables

Revision ID: 0004_biomarker_registry_tables
Revises: 0003_sources_tables
Create Date: 2025-12-19

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0004_biomarker_registry_tables"
down_revision = "0003_sources_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE lab_indicators
            ADD COLUMN IF NOT EXISTS loinc_code TEXT,
            ADD COLUMN IF NOT EXISTS synonyms TEXT[],
            ADD COLUMN IF NOT EXISTS description TEXT,
            ADD COLUMN IF NOT EXISTS critical_low FLOAT,
            ADD COLUMN IF NOT EXISTS critical_high FLOAT;
        """
    )

    op.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS lab_indicators_loinc_code_uq
            ON lab_indicators (loinc_code)
            WHERE loinc_code IS NOT NULL;
        """
    )

    op.execute(
        """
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
        """
    )

    op.execute(
        """
        CREATE INDEX IF NOT EXISTS lab_indicator_reference_ranges_indicator_id_idx
            ON lab_indicator_reference_ranges (indicator_id);
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS lab_indicator_reference_ranges_indicator_id_idx;")
    op.execute("DROP TABLE IF EXISTS lab_indicator_reference_ranges CASCADE;")

    op.execute("DROP INDEX IF EXISTS lab_indicators_loinc_code_uq;")

    op.execute(
        """
        ALTER TABLE lab_indicators
            DROP COLUMN IF EXISTS critical_high,
            DROP COLUMN IF EXISTS critical_low,
            DROP COLUMN IF EXISTS description,
            DROP COLUMN IF EXISTS synonyms,
            DROP COLUMN IF EXISTS loinc_code;
        """
    )
