import uuid

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("pgvector")

from sqlalchemy import select  # noqa: E402
from sqlalchemy.dialects import postgresql  # noqa: E402

from app.models.chunk import Chunk  # noqa: E402
from app.services.retrieval.access import (
    chunk_access_clause,
    organization_documents_clause,
)  # noqa: E402


def test_no_user_means_no_restriction():
    assert chunk_access_clause(Chunk.document_id, None) is None


def test_clause_limits_to_org_wide_or_own_documents():
    uid = uuid.uuid4()
    stmt = select(Chunk.id).where(chunk_access_clause(Chunk.document_id, uid))
    sql = str(stmt.compile(dialect=postgresql.dialect()))
    assert (
        "documents.visibility" in sql and "documents.uploaded_by" in sql
    )


def test_service_clause_only_includes_organization_visible_documents():
    stmt = select(Chunk.id).where(
        organization_documents_clause(Chunk.document_id, uuid.uuid4())
    )
    sql = str(stmt.compile(dialect=postgresql.dialect()))

    assert "documents.visibility" in sql
    assert "organization" in sql
    assert "documents.uploaded_by" not in sql
