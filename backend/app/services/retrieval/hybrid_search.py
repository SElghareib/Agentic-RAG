"""Hybrid search combining vector and keyword results using weighted Reciprocal Rank Fusion (RRF)"""

import logging
from typing import Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.chunk import Chunk
from app.services.retrieval.keyword_search import KeywordSearchService
from app.services.retrieval.vector_search import VectorSearchService

logger = logging.getLogger(__name__)


class HybridSearchService:
    """
    Combines vector and keyword search results using weighted Reciprocal Rank Fusion.

    RRF: score(d) = Σ weight_i / (k + rank_i(d)), with k = 60.

    - Vector search: pgvector cosine distance (semantic similarity)
    - Keyword search: Postgres full-text search ranked with ts_rank (not BM25)

    The two searches run one after the other: an AsyncSession cannot run
    concurrent operations, so asyncio.gather on one session would fail.
    """

    def __init__(self, session: AsyncSession, rrf_k: int = 60):
        self.session = session
        self.rrf_k = rrf_k

        self.vector_search = VectorSearchService(session)
        self.keyword_search = KeywordSearchService(session)

    async def search(
        self,
        query: str,
        query_embedding: list[float],
        organization_id: UUID,
        top_k: int = 5,
        vector_weight: Optional[float] = None,
        document_ids: Optional[list[UUID]] = None,
        user_id: Optional[UUID] = None,
        organization_only: bool = False,
    ) -> list[dict]:
        """
        Returns up to top_k dicts, best first, each with:
        chunk, hybrid_score, vector_score (cosine similarity, None if the chunk
        was not in the vector candidates), keyword_score (ts_rank, None if no
        keyword match), content, metadata, document_id.
        """
        if vector_weight is None:
            vector_weight = settings.HYBRID_SEARCH_ALPHA
        candidates = top_k * 2  # fetch more than top_k so fusion has something to merge

        # Each search runs in a SAVEPOINT: if its SQL fails, only the savepoint rolls
        # back (a failed statement otherwise poisons the whole transaction, and a full
        # rollback would also discard the caller's pending writes).
        try:
            async with self.session.begin_nested():
                vector_results = await self.vector_search.search(
                    query_embedding=query_embedding,
                    organization_id=organization_id,
                    top_k=candidates,
                    document_ids=document_ids,
                    user_id=user_id,
                    organization_only=organization_only,
                )
        except Exception as e:
            logger.error(f"Vector search failed: {e}", exc_info=True)
            vector_results = []

        try:
            async with self.session.begin_nested():
                keyword_results = await self.keyword_search.search(
                    query=query,
                    organization_id=organization_id,
                    top_k=candidates,
                    document_ids=document_ids,
                    user_id=user_id,
                    organization_only=organization_only,
                )
        except Exception as e:
            logger.error(f"Keyword search failed: {e}", exc_info=True)
            keyword_results = []

        fused: dict[UUID, dict] = {}
        keyword_weight = 1.0 - vector_weight

        for rank, (chunk, sim) in enumerate(vector_results, start=1):
            entry = fused.setdefault(chunk.id, self._new_entry(chunk))
            entry["vector_score"] = sim
            entry["hybrid_score"] += vector_weight / (self.rrf_k + rank)

        for rank, (chunk, ts_rank) in enumerate(keyword_results, start=1):
            entry = fused.setdefault(chunk.id, self._new_entry(chunk))
            entry["keyword_score"] = ts_rank
            entry["hybrid_score"] += keyword_weight / (self.rrf_k + rank)

        results = sorted(fused.values(), key=lambda e: e["hybrid_score"], reverse=True)[:top_k]
        logger.info(
            f"Hybrid search: {len(vector_results)} vector + {len(keyword_results)} keyword "
            f"-> {len(results)} fused"
        )
        return results

    @staticmethod
    def _new_entry(chunk: Chunk) -> dict:
        return {
            "chunk": chunk,
            "hybrid_score": 0.0,
            "vector_score": None,
            "keyword_score": None,
            "content": chunk.content,
            "metadata": chunk.meta,
            "document_id": chunk.document_id,
        }
