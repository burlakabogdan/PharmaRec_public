"""add_ingested_field_to_sources

Revision ID: 0006_add_ingested_field_to_sources
Revises: 0005_documents_source_provenance
Create Date: 2025-12-22 23:38:32.814507

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5ba526b552b6'
down_revision = '0005_documents_source_provenance'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('sources_articles', sa.Column('ingested', sa.Boolean(), nullable=True))
    op.add_column('sources_raw_texts', sa.Column('ingested', sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column('sources_raw_texts', 'ingested')
    op.drop_column('sources_articles', 'ingested')
