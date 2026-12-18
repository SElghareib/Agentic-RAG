"""Machine-facing, read-only API for organization-shared knowledge retrieval."""

import time
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.service_auth import ServicePrincipal, issue_service_token, require_service_scope
from app.core.database import get_db
from app.models.document import Document
from app.schemas.retrieval import Citation
from app.services.ingestion.embedder import EmbeddingService
from app.services.retrieval.hybrid_search import HybridSearchService

router = APIRouter()


class KnowledgeSearchRequest(BaseModel):
    organization_id: UUID
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=10)


class KnowledgeSearchResponse(BaseModel):
    organization_id: UUID
    query: str
    citations: list[Citation]
    insufficient_evidence: bool
    latency_ms: float


@router.post("/token", summary="Exchange a service credential for a short-lived token")
async def create_service_token(token: dict = Depends(issue_service_token)):
    return token


@router.get("/health", summary="Check the integration API")
async def integration_health(
    _principal: ServicePrincipal = Depends(require_service_scope("integrations:health")),
):
    return {"status": "healthy", "service": "agentic-rag", "contract_version": "1"}


@router.post("/knowledge/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    request: KnowledgeSearchRequest,
    principal: ServicePrincipal = Depends(require_service_scope("knowledge:search")),
    db: AsyncSession = Depends(get_db),
):
    """Search only organization-visible documents in an allowlisted organization."""
    if request.organization_id not in principal.organization_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Service is not allowed to access this organization",
        )

    started_at = time.perf_counter()
    try:
        embedding = await EmbeddingService().embed_query(request.query)
        rows = await HybridSearchService(db).search(
            query=request.query,
            query_embedding=embedding,
            organization_id=request.organization_id,
            top_k=request.top_k,
            organization_only=True,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Knowledge retrieval is temporarily unavailable",
        ) from exc

    document_ids = {row["chunk"].document_id for row in rows}
    documents_result = (
        await db.execute(
            select(Document.id, Document.filename).where(
                Document.id.in_(document_ids),
                Document.organization_id == request.organization_id,
            )
        )
        if document_ids
        else None
    )
    document_names = {
        document_id: filename
        for document_id, filename in (documents_result.all() if documents_result else [])
    }

    citations = [
        Citation(
            chunk_id=row["chunk"].id,
            document_id=row["chunk"].document_id,
            text=row["chunk"].content[:1200],
            score=float(row["hybrid_score"]),
            rank=rank,
            filename=document_names.get(row["chunk"].document_id),
            chunk_index=row["chunk"].chunk_index,
        )
        for rank, row in enumerate(rows, start=1)
    ]
    return KnowledgeSearchResponse(
        organization_id=request.organization_id,
        query=request.query,
        citations=citations,
        insufficient_evidence=not citations,
        latency_ms=(time.perf_counter() - started_at) * 1000,
    )
