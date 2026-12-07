import uuid

import pytest

pytest.importorskip("sqlalchemy")
pytest.importorskip("pgvector")

from sqlalchemy import select  # noqa: E402
from sqlalchemy.dialects import postgresql  # noqa: E402

from app.models.chunk import Chunk  # noqa: E402
from app.services.retrieval.access import chunk_access_clause  # noqa: E402


def test_no_user_means_no_restriction():
    assert chunk_access_clause(Chunk.document_id, None) is None


def test_clause_limits_to_org_wide_or_own_documents():
    uid = uuid.uuid4()
    stmt = select(Chunk.id).where(chunk_access_clause(Chunk.document_id, uid))
    sql = str(stmt.compile(dialect=postgresql.dialect()))
    assert "documents.visibility" in sql and "documents.uploaded_by" in sql
