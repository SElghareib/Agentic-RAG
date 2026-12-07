"""Per-document visibility (organization-wide or private to the uploader)

Revision ID: 002
Revises: 001
"""

import sqlalchemy as sa

from alembic import op

revision = "002"
down_revision = "001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "documents",
        sa.Column("visibility", sa.String(), nullable=False, server_default="organization"),
    )


def downgrade() -> None:
    op.drop_column("documents", "visibility")
