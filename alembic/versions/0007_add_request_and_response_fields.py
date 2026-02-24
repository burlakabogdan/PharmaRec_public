"""add request and response columns to execution_logs

Revision ID: 476f652d9ebc
Revises: 0006_add_ingested_field_to_sources
Create Date: 2026-01-05 22:09:03.340891

"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '476f652d9ebc'
down_revision = '5ba526b552b6'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('execution_logs', sa.Column('request_data', sa.dialects.postgresql.JSONB(), nullable=True))
    op.add_column('execution_logs', sa.Column('response_data', sa.dialects.postgresql.JSONB(), nullable=True))


def downgrade() -> None:
    op.drop_column('execution_logs', 'response_data')
    op.drop_column('execution_logs', 'request_data')
