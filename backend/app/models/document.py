"""Document model for tracking uploaded files"""

import uuid
from typing import TYPE_CHECKING, Optional

from sqlalchemy import BigInteger, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.chunk import Chunk
    from app.models.user import User, Organization


class DocumentStatus:
    """Document processing statuses"""

    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class DocumentVisibility:
    """Who in the organization can see a document and search its chunks"""

    ORGANIZATION = "organization"  # every member of the organization
    PRIVATE = "private"  # only the user who uploaded it

    ALL = (ORGANIZATION, PRIVATE)


class Document(Base):
    """Document model representing an uploaded file"""

    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid4,
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Nullable so ondelete="SET NULL" can actually apply when a user is deleted
    uploaded_by: Mapped[Optional[uuid.UUID]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    filename: Mapped[str] = mapped_column(String, nullable=False)
    file_hash: Mapped[str] = mapped_column(String, nullable=False, index=True)  # SHA256
    mime_type: Mapped[str] = mapped_column(String, nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    chunk_count: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(
        String,
        default=DocumentStatus.PROCESSING,
        index=True,
    )
    visibility: Mapped[str] = mapped_column(
        String,
        default=DocumentVisibility.ORGANIZATION,
        server_default=DocumentVisibility.ORGANIZATION,
        nullable=False,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # "metadata" is reserved on declarative classes; see Chunk.meta.
    meta: Mapped[Optional[dict]] = mapped_column(
        "metadata",
        JSONB,
        nullable=True,
        comment="Additional document metadata",
    )

    # Relationships
    # passive_deletes: let Postgres' ON DELETE CASCADE remove chunks; an async
    # session can't lazy-load the collection to cascade in Python.
    chunks: Mapped[list["Chunk"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    organization: Mapped["Organization"] = relationship(
        back_populates="documents",
    )
    uploaded_by_user: Mapped[Optional["User"]] = relationship(
        back_populates="documents",
        foreign_keys=[uploaded_by],
    )

    __table_args__ = (
        Index("ix_documents_org_status", "organization_id", "status"),
    )

    def __repr__(self) -> str:
        return f"<Document {self.filename} ({self.status})>"
