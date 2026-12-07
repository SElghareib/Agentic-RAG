"""Chunk model with pgvector embedding and full-text search support"""

import uuid
from typing import TYPE_CHECKING, Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Computed,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.document import Document


class Chunk(Base):
    """Chunk model representing a text segment from a document with embeddings"""

    __tablename__ = "chunks"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # "metadata" is a reserved attribute name on SQLAlchemy declarative classes
    # (it holds the MetaData object), so the attribute is `meta` while the
    # database column keeps the name "metadata".
    meta: Mapped[Optional[dict]] = mapped_column(
        "metadata",
        JSONB,
        comment="Chunk index, filename, character offsets, etc.",
    )
    # BGE-M3 uses 1024 dimensions; configurable via settings
    embedding: Mapped[Optional[list[float]]] = mapped_column(Vector(dim=1024))
    embedding_norm: Mapped[Optional[float]] = mapped_column(
        Float,
        comment="Pre-computed L2 norm of the embedding",
    )
    # Generated tsvector column for full-text search (ts_rank scoring)
    keywords: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed("to_tsvector('english', content)", persisted=True),
    )

    # Relationships
    document: Mapped["Document"] = relationship(
        back_populates="chunks",
    )

    __table_args__ = (
        # GIN index for full-text search (the document_id / organization_id
        # indexes come from index=True on the columns above)
        Index("ix_chunks_keywords", "keywords", postgresql_using="gin"),
    )

    def __repr__(self) -> str:
        return f"<Chunk {self.chunk_index} of Document {self.document_id}>"
