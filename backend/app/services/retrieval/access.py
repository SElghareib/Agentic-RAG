"""Document-level access control shared by search and the document routes"""

from typing import Optional
from uuid import UUID

from sqlalchemy import ColumnElement, or_, select

from app.models.document import Document, DocumentVisibility


def visible_documents_clause(user_id: UUID) -> ColumnElement[bool]:
    """
    SQL condition for Document rows this user may see inside their organization:
    organization-wide documents, plus private ones they uploaded.
    (Callers still filter by organization_id.)
    """
    return or_(
        Document.visibility == DocumentVisibility.ORGANIZATION,
        Document.uploaded_by == user_id,
    )


def chunk_access_clause(chunk_document_id_col, user_id: Optional[UUID]):
    """
    Condition restricting chunks to visible documents, or None when user_id is None
    (internal callers that deliberately search the whole organization).
    """
    if user_id is None:
        return None
    return chunk_document_id_col.in_(select(Document.id).where(visible_documents_clause(user_id)))
