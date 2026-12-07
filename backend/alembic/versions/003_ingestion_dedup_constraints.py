"""Prevent concurrent duplicate ingestion within a visibility scope."""

from alembic import op

revision = "003_ingestion_dedup"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Organization-wide duplicates are unique per organization. Private files
    # may repeat across uploaders, so their uniqueness includes uploaded_by.
    op.execute(
        "CREATE UNIQUE INDEX uq_documents_org_hash_ready "
        "ON documents (organization_id, file_hash) "
        "WHERE visibility = 'organization' AND status IN ('ready', 'processing')"
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_documents_private_hash_ready "
        "ON documents (organization_id, uploaded_by, file_hash) "
        "WHERE visibility = 'private' AND status IN ('ready', 'processing')"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS uq_documents_private_hash_ready")
    op.execute("DROP INDEX IF EXISTS uq_documents_org_hash_ready")
