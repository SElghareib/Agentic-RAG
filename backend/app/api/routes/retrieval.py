"""Retrieval endpoints for hybrid search debugging and testing"""

import logging
import time
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_organization_id_from_request
from app.core.database import get_db
from app.models.user import User
from app.schemas.retrieval import (
    ChunkResponse,
    RetrievalRequest,
    RetrievalResponse,
    RetrievalResult,
)
from app.services.ingestion.embedder import EmbeddingService
from app.services.retrieval.access import chunk_access_clause
from app.services.retrieval.hybrid_search import HybridSearchService

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/search", response_model=RetrievalResponse)
async def search(
    request: RetrievalRequest,
    current_user: User = Depends(get_current_user),
    organization_id: UUID = Depends(get_organization_id_from_request),
    db: AsyncSession = Depends(get_db),
):
    """
    Perform hybrid search across indexed documents

    Combines vector similarity search with keyword (Postgres full-text, ts_rank) search using
    Reciprocal Rank Fusion (RRF) to produce ranked results.

    Useful for debugging retrieval quality before integrating with LLM.
    """
    start_time = time.time()

    # Generate query embedding
    embedder = EmbeddingService()
    try:
        query_embedding = await embedder.embed_query(request.query)
    except Exception as e:
        logger.error(f"Embedding generation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate query embedding",
        )

    # Perform hybrid search
    hybrid_search = HybridSearchService(db)
    try:
        results = await hybrid_search.search(
            query=request.query,
            query_embedding=query_embedding,
            organization_id=organization_id,
            top_k=request.top_k,
            vector_weight=request.vector_weight,
            document_ids=request.document_ids,
            user_id=current_user.id,
        )
    except Exception as e:
        logger.error(f"Hybrid search failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Search failed",
        )

    # Format results
    formatted_results = []
    for rank, item in enumerate(results, start=1):
        chunk = item["chunk"]
        formatted_results.append(
            RetrievalResult(
                chunk=ChunkResponse(
                    id=chunk.id,
                    content=chunk.content,
                    chunk_index=chunk.chunk_index,
                    document_id=chunk.document_id,
                    metadata=chunk.meta,
                ),
                hybrid_score=item["hybrid_score"],
                vector_score=item.get("vector_score"),
                keyword_score=item.get("keyword_score"),
                rank=rank,
            )
        )

    total_time_ms = (time.time() - start_time) * 1000

    logger.info(f"Search completed: {len(formatted_results)} results in {total_time_ms:.2f}ms")

    return RetrievalResponse(
        query=request.query,
        results=formatted_results,
        total_time_ms=total_time_ms,
        vector_results_count=sum(1 for r in results if r.get("vector_score") is not None),
        keyword_results_count=sum(1 for r in results if r.get("keyword_score") is not None),
    )


@router.get("/chunks/{chunk_id}")
async def get_chunk(
    chunk_id: UUID,
    current_user: User = Depends(get_current_user),
    organization_id: UUID = Depends(get_organization_id_from_request),
    db: AsyncSession = Depends(get_db),
):
    """Get a specific chunk by ID"""
    from sqlalchemy import select

    from app.models.chunk import Chunk

    result = await db.execute(
        select(Chunk).where(
            Chunk.id == chunk_id,
            Chunk.organization_id == organization_id,
            chunk_access_clause(Chunk.document_id, current_user.id),
        )
    )
    chunk = result.scalar_one_or_none()

    if not chunk:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chunk not found",
        )

    return {
        "id": chunk.id,
        "content": chunk.content,
        "chunk_index": chunk.chunk_index,
        "document_id": chunk.document_id,
        "metadata": chunk.meta,
    }
