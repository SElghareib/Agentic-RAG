"""Application configuration using Pydantic Settings"""

from functools import lru_cache
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables"""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",  # a shared .env may hold keys (e.g. compose variables) this app doesn't read
    )

    # Application
    APP_NAME: str = "RAG Assistant"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    API_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"  # development, staging, production
    # Keep portfolio startup lightweight; opt in only when testing real retrieval.
    DEMO_SEED_CONTENT: bool = False
    INSTANCE_ID: Optional[str] = None  # Unique instance identifier for tracing

    # Database
    DB_HOST: str = "localhost"
    DB_PORT: int = 5432
    DB_USER: str = "raguser"
    DB_PASSWORD: str = "ragpassword"
    DB_NAME: str = "ragdb"
    DATABASE_URL: str = "postgresql+asyncpg://raguser:ragpassword@localhost:5432/ragdb"

    # Redis (Celery)
    REDIS_URL: str = "redis://localhost:6379/0"

    # Observability (OpenTelemetry/Jaeger)
    OTEL_SERVICE_NAME: str = "rag-backend"
    OTEL_EXPORTER_ENDPOINT: Optional[str] = "http://jaeger:4317"  # OTLP gRPC endpoint
    OTEL_AUTH_TOKEN: Optional[str] = None

    # Security & Auth
    API_SECRET_KEY: str = "change-this-in-production"
    SERVICE_TOKEN_SIGNING_KEY: str = ""
    SERVICE_CLIENTS_JSON: str = "{}"
    SERVICE_TOKEN_TTL_SECONDS: int = Field(default=900, ge=60, le=3600)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    # Shared with Nexus OMS and Aegis for the local portfolio demo.
    DEMO_ADMIN_PASSWORD: str = "NexusAdmin123!"
    DEMO_OPERATOR_PASSWORD: str = "NexusOperator123!"
    DEMO_VIEWER_PASSWORD: str = "NexusViewer123!"

    # Rate Limiting (per client IP)
    RATE_LIMIT_PER_MINUTE: int = 60
    # Browser origins are explicit; wildcard CORS is incompatible with credentials.
    CORS_ORIGINS: List[str] = ["http://localhost:3000"]

    # File Upload
    MAX_FILE_SIZE_MB: int = 50
    # Uploaded files must live on storage shared by the API and the Celery worker
    # (a named volume in docker-compose); they run in separate containers.
    UPLOAD_DIR: str = "/data/uploads"
    ALLOWED_MIME_TYPES: List[str] = [
        "application/pdf",
        "text/markdown",
        "text/plain",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ]

    # Embedding Model (Local - BGE-M3)
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    EMBEDDING_DIMENSION: int = 1024
    EMBEDDING_BATCH_SIZE: int = 32
    EMBEDDING_DEVICE: str = "cpu"  # cpu or cuda

    # LLM Configuration (DashScope/Qwen, OpenAI-compatible endpoint)
    LLM_PROVIDER: str = "dashscope"
    DASHSCOPE_API_KEY: Optional[str] = None
    # DashScope keys are region-specific; the base URL must match the key's region:
    #   Singapore:       https://dashscope-intl.aliyuncs.com/compatible-mode/v1
    #   China (Beijing): https://dashscope.aliyuncs.com/compatible-mode/v1
    QWEN_BASE_URL: str = "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    QWEN_MODEL: str = "qwen-max"
    LLM_MAX_TOKENS: int = 2048
    LLM_TEMPERATURE: float = 0.7
    LLM_TIMEOUT_SECONDS: int = 60

    # Guardrails
    GUARDRAILS_ENABLED: bool = True
    GUARDRAILS_USE_LLM: bool = False  # extra LLM call per request; pattern checks only by default
    # Mask emails / US phone numbers in answers. Off by default because it also masks
    # legitimate contact details from the user's own documents. Non-streaming only:
    # a streamed answer has already left the server by the time it can be checked.
    GUARDRAILS_REDACT_OUTPUT_PII: bool = False

    # RAG Configuration
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50
    RETRIEVAL_TOP_K: int = 5
    HYBRID_SEARCH_ALPHA: float = 0.5  # default vector weight in hybrid search (keyword = 1 - alpha)
    # A retrieved chunk with no keyword match must reach this cosine similarity to count
    # as evidence. UNCALIBRATED starting value: tune it on a labelled eval set.
    RETRIEVAL_MIN_SIMILARITY: float = 0.30
    # Optional cross-encoder reranking (off by default; unevaluated, see Reranker docstring)
    RERANK_ENABLED: bool = False
    RERANK_MODEL: str = "BAAI/bge-reranker-v2-m3"
    RERANK_CANDIDATES: int = 20  # fused candidates fed to the reranker
    RAG_MAX_CONTEXT_CHARS: int = 4000  # total characters of retrieved context sent to the LLM

    # Conversation Memory
    MEMORY_WINDOW_SIZE: int = 10  # Number of messages to keep in context

    # Evaluation
    GOLDEN_DATASET_PATH: str = "./evals/dataset.json"

    @property
    def max_file_size_bytes(self) -> int:
        return self.MAX_FILE_SIZE_MB * 1024 * 1024


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()


settings = get_settings()
