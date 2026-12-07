"""Common Pydantic schemas used across multiple endpoints"""

from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class BaseSchema(BaseModel):
    """Base schema with common configuration"""

    model_config = ConfigDict(from_attributes=True)


class TimestampMixin(BaseModel):
    """Mixin for created_at/updated_at timestamps"""

    created_at: datetime
    updated_at: Optional[datetime] = None


class PaginationParams(BaseModel):
    """Common pagination parameters"""

    skip: int = 0
    limit: int = 20


class PaginatedResponse(BaseModel):
    """Generic paginated response wrapper"""

    items: list
    total: int
    skip: int
    limit: int


class ErrorDetail(BaseModel):
    """Error response schema"""

    error: str
    detail: Optional[str] = None


class HealthCheck(BaseModel):
    """Health check response"""

    status: str
    version: Optional[str] = None


# Conversation schemas
#
# ORM models expose the JSONB "metadata" column as `meta` (the name `metadata` is
# reserved by SQLAlchemy), so response schemas read `meta` from the ORM object but
# still serialise the field as "metadata".
class ConversationCreate(BaseModel):
    """Schema for creating a conversation"""

    title: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class ConversationUpdate(BaseModel):
    """Schema for updating a conversation (request body)"""

    title: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class MessageResponse(BaseModel):
    """Schema for a message in a conversation"""

    id: UUID
    role: str
    content: str
    citations: Optional[list] = None
    metadata: Optional[Dict[str, Any]] = Field(
        default=None, validation_alias=AliasChoices("meta", "metadata")
    )
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConversationResponse(BaseModel):
    """Schema for a conversation response (no messages: relationships can't be
    lazy-loaded from an async session, so they are only returned where loaded)"""

    id: UUID
    title: Optional[str] = None
    user_id: UUID
    organization_id: UUID
    metadata: Optional[Dict[str, Any]] = Field(
        default=None, validation_alias=AliasChoices("meta", "metadata")
    )
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ConversationDetailResponse(ConversationResponse):
    """Conversation with its messages"""

    messages: list[MessageResponse] = []


class ConversationListResponse(BaseModel):
    """Schema for listing conversations"""

    conversations: list[ConversationResponse]
    total: int
