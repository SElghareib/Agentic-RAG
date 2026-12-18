"""Document visibility predicates shared by user and service retrieval paths."""

from typing import Optional
from uuid import UUID

from sqlalchemy import ColumnElement, or_, select

from app.models.document import Document, DocumentVisibility


def visible_documents_clause(user_id: UUID) -> ColumnElement[bool]:
    """Organization documents plus private documents uploaded by this user."""
    return or_(
        Document.visibility == DocumentVisibility.ORGANIZATION,
        Document.uploaded_by == user_id,
    )


def chunk_access_clause(chunk_document_id_col, user_id: Optional[UUID]):
    """Limit chunks to a user's visible documents when a human identity is present."""
    if user_id is None:
        return None
    return chunk_document_id_col.in_(select(Document.id).where(visible_documents_clause(user_id)))


def organization_documents_clause(chunk_document_id_col, organization_id: UUID):
    """Service accounts see organization-shared documents, never private uploads."""
    return chunk_document_id_col.in_(
        select(Document.id).where(
            Document.organization_id == organization_id,
            Document.visibility == DocumentVisibility.ORGANIZATION,
        )
    )
