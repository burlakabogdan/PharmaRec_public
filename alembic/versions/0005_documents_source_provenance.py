"""documents.source_id + cascade provenance

Revision ID: 0005_documents_source_provenance
Revises: 0004_biomarker_registry_tables
Create Date: 2025-12-21

"""

from alembic import op

# revision identifiers, used by Alembic.
revision = "0005_documents_source_provenance"
down_revision = "0004_biomarker_registry_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        ALTER TABLE documents
            ADD COLUMN IF NOT EXISTS source_id BIGINT;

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
        """
    )

    op.execute(
        """
        DO $$
        DECLARE
            cname text;
        BEGIN
            SELECT c.conname INTO cname
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_class ft ON ft.oid = c.confrelid
            WHERE t.relname = 'edges'
              AND ft.relname = 'documents'
              AND c.contype = 'f';
            IF cname IS NOT NULL THEN
                EXECUTE format('ALTER TABLE edges DROP CONSTRAINT %I', cname);
            END IF;
        END $$;

        ALTER TABLE edges
            ADD CONSTRAINT edges_source_doc_id_fkey
            FOREIGN KEY (source_doc_id)
            REFERENCES documents(id)
            ON DELETE CASCADE;
        """
    )

    op.execute(
        """
        DO $$
        DECLARE
            cname text;
        BEGIN
            SELECT c.conname INTO cname
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_class ft ON ft.oid = c.confrelid
            WHERE t.relname = 'quarantine'
              AND ft.relname = 'documents'
              AND c.contype = 'f';
            IF cname IS NOT NULL THEN
                EXECUTE format('ALTER TABLE quarantine DROP CONSTRAINT %I', cname);
            END IF;
        END $$;

        ALTER TABLE quarantine
            ADD CONSTRAINT quarantine_source_doc_id_fkey
            FOREIGN KEY (source_doc_id)
            REFERENCES documents(id)
            ON DELETE CASCADE;
        """
    )

    op.execute(
        """
        DO $$
        DECLARE
            cname text;
        BEGIN
            SELECT c.conname INTO cname
            FROM pg_constraint c
            JOIN pg_class t ON t.oid = c.conrelid
            JOIN pg_class ft ON ft.oid = c.confrelid
            WHERE t.relname = 'execution_logs'
              AND ft.relname = 'documents'
              AND c.contype = 'f';
            IF cname IS NOT NULL THEN
                EXECUTE format('ALTER TABLE execution_logs DROP CONSTRAINT %I', cname);
            END IF;
        END $$;

        ALTER TABLE execution_logs
            ADD CONSTRAINT execution_logs_doc_id_fkey
            FOREIGN KEY (doc_id)
            REFERENCES documents(id)
            ON DELETE CASCADE;
        """
    )


def downgrade() -> None:
    op.execute(
        """
        ALTER TABLE execution_logs
            DROP CONSTRAINT IF EXISTS execution_logs_doc_id_fkey;

        ALTER TABLE execution_logs
            ADD CONSTRAINT execution_logs_doc_id_fkey
            FOREIGN KEY (doc_id)
            REFERENCES documents(id);
        """
    )

    op.execute(
        """
        ALTER TABLE quarantine
            DROP CONSTRAINT IF EXISTS quarantine_source_doc_id_fkey;

        ALTER TABLE quarantine
            ADD CONSTRAINT quarantine_source_doc_id_fkey
            FOREIGN KEY (source_doc_id)
            REFERENCES documents(id);
        """
    )

    op.execute(
        """
        ALTER TABLE edges
            DROP CONSTRAINT IF EXISTS edges_source_doc_id_fkey;

        ALTER TABLE edges
            ADD CONSTRAINT edges_source_doc_id_fkey
            FOREIGN KEY (source_doc_id)
            REFERENCES documents(id);
        """
    )

    op.execute(
        """
        ALTER TABLE documents
            DROP CONSTRAINT IF EXISTS documents_source_id_fkey;

        DROP INDEX IF EXISTS documents_source_id_uq;

        ALTER TABLE documents
            DROP COLUMN IF EXISTS source_id;
        """
    )
