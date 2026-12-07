"""Pydantic schemas package for API validation"""

from app.schemas.auth import (
    OrganizationCreate,
    OrganizationResponse,
    Token,
    UserCreate,
    UserLogin,
    UserResponse,
)
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationResponse,
    MessageResponse,
    StreamChunk,
)
from app.schemas.common import (
    BaseSchema,
    ErrorDetail,
    HealthCheck,
    PaginatedResponse,
    PaginationParams,
)
from app.schemas.document import (
    DocumentFilter,
    DocumentListResponse,
    DocumentResponse,
    DocumentUploadResponse,
)
from app.schemas.retrieval import (
    ChunkResponse,
    Citation,
    RetrievalRequest,
    RetrievalResponse,
)

__all__ = [
    # Common
    "BaseSchema",
    "ErrorDetail",
    "HealthCheck",
    "PaginatedResponse",
    "PaginationParams",
    # Auth
    "Token",
    "UserCreate",
    "UserLogin",
    "UserResponse",
    "OrganizationCreate",
    "OrganizationResponse",
    # Document
    "DocumentResponse",
    "DocumentUploadResponse",
    "DocumentListResponse",
    "DocumentFilter",
    # Retrieval
    "RetrievalRequest",
    "RetrievalResponse",
    "ChunkResponse",
    "Citation",
    # Chat
    "ChatRequest",
    "ChatResponse",
    "MessageResponse",
    "ConversationResponse",
    "StreamChunk",
]
