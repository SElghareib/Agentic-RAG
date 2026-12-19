"""FastAPI application factory with OpenTelemetry instrumentation"""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.api.routes import (
    auth,
    chat,
    conversations,
    documents,
    evals,
    integrations,
    retrieval,
)
from app.core.config import settings
from app.core.database import async_session_maker, close_db, init_db
from app.core.observability import init_observability, shutdown_observability
from app.middleware.observability import ObservabilityMiddleware
from app.middleware.rate_limiter import setup_rate_limiter

# Application loggers are silent below WARNING unless the root logger is configured
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager for startup/shutdown events"""

    # Startup
    logger.info("Starting RAG Assistant API...")

    if (
        settings.ENVIRONMENT == "production"
        and settings.API_SECRET_KEY == "change-this-in-production"
    ):
        raise RuntimeError("API_SECRET_KEY must be set to a real secret in production")

    # Initialize OpenTelemetry
    init_observability(settings.OTEL_SERVICE_NAME)

    # Initialize database
    await init_db()

    # Build the portfolio demo automatically on first boot. The seeder uses the
    # production chunker, BGE-M3 embeddings and hybrid retriever; it is idempotent
    # and is intentionally excluded from production deployments.
    if settings.ENVIRONMENT.strip().lower() == "demo":
        from scripts.seed_demo import seed_demo_data

        async with async_session_maker() as seed_session:
            try:
                seeded = await seed_demo_data(seed_session)
                await seed_session.commit()
                logger.info("Agentic-RAG demo data ready: %s", seeded)
            except Exception:
                await seed_session.rollback()
                logger.exception("Agentic-RAG demo initialization failed")
                raise

    logger.info(f"✓ {settings.APP_NAME} v{settings.APP_VERSION} started")
    logger.info(f"  Debug mode: {settings.DEBUG}")
    logger.info(f"  API prefix: {settings.API_PREFIX}")
    logger.info(f"  Environment: {settings.ENVIRONMENT}")
    logger.info(f"  Tracing enabled: {bool(settings.OTEL_EXPORTER_ENDPOINT)}")

    yield

    # Shutdown
    logger.info("Shutting down RAG Assistant API...")
    await close_db()
    shutdown_observability()
    logger.info("✓ Shutdown complete")


def create_app() -> FastAPI:
    """Create and configure FastAPI application"""

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Production-grade RAG system with hybrid search, multi-tenancy, and observability",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Middleware is added innermost-first: the last one added runs first.
    # Rate limiting (per client IP)
    setup_rate_limiter(app)

    # Add observability middleware (trace IDs, latency, request logging)
    app.add_middleware(ObservabilityMiddleware)

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # OpenTelemetry server spans. Added after the others so it is outermost and
    # the span already exists when ObservabilityMiddleware runs.
    FastAPIInstrumentor.instrument_app(app, excluded_urls="health,ready,metrics")

    # Register exception handlers
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """Global exception handler for unhandled errors"""
        logger.error(f"Unhandled exception: {exc}", exc_info=True)

        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error",
                "detail": str(exc) if settings.DEBUG else "An unexpected error occurred",
            },
        )

    # Include routers
    app.include_router(auth.router, prefix=f"{settings.API_PREFIX}/auth", tags=["Authentication"])
    app.include_router(
        documents.router, prefix=f"{settings.API_PREFIX}/documents", tags=["Documents"]
    )
    app.include_router(
        retrieval.router, prefix=f"{settings.API_PREFIX}/retrieval", tags=["Retrieval"]
    )
    app.include_router(chat.router, prefix=f"{settings.API_PREFIX}/chat", tags=["Chat"])
    app.include_router(
        conversations.router, prefix=f"{settings.API_PREFIX}/conversations", tags=["Conversations"]
    )
    app.include_router(evals.router, prefix=f"{settings.API_PREFIX}/evals", tags=["Evaluation"])
    app.include_router(
        integrations.router,
        prefix=f"{settings.API_PREFIX}/integrations",
        tags=["Integrations"],
    )

    # Health check endpoint
    @app.get("/health", tags=["Health"])
    async def health_check():
        """Health check endpoint"""
        return {
            "status": "healthy",
            "version": settings.APP_VERSION,
        }

    @app.get("/", tags=["Root"])
    async def root():
        """Root endpoint"""
        return {
            "name": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
        }

    return app


# Create app instance
app = create_app()
