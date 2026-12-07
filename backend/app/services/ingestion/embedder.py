"""Embedding service using local sentence-transformers (BGE-M3)"""

import asyncio
import logging
from functools import lru_cache
from typing import Optional

import numpy as np
from sentence_transformers import SentenceTransformer

from app.core.config import settings
from app.core.tracing import phase
from app.services.ingestion.chunker import ChunkData

logger = logging.getLogger(__name__)


@lru_cache(maxsize=2)
def _load_model(model_name: str, device: str) -> SentenceTransformer:
    """Load the embedding model once per process.

    EmbeddingService is instantiated per request; without this cache every request
    would reload a ~2 GB model.
    """
    logger.info(f"Loading embedding model: {model_name} on {device}")
    model = SentenceTransformer(model_name, device=device)
    logger.info("Embedding model loaded successfully")
    return model


class EmbeddingService:
    """
    Generates embeddings for text chunks using local models.

    Uses BGE-M3 model which supports:
    - Dense retrieval (vector similarity)
    - Multi-lingual text
    - Long context (up to 8192 tokens)
    """

    def __init__(self, model_name: Optional[str] = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self.device = settings.EMBEDDING_DEVICE
        self.batch_size = settings.EMBEDDING_BATCH_SIZE

    @property
    def model(self) -> SentenceTransformer:
        """The process-wide shared model (loaded lazily on first use)"""
        return _load_model(self.model_name, self.device)

    def _encode(self, texts: list[str] | str, **kwargs) -> np.ndarray:
        return self.model.encode(
            texts,
            normalize_embeddings=True,  # unit vectors, so cosine distance is meaningful
            convert_to_numpy=True,
            show_progress_bar=False,
            **kwargs,
        )

    async def embed_batch(self, chunks: list[ChunkData]) -> list[ChunkData]:
        """
        Generate embeddings for a batch of chunks.

        Args:
            chunks: List of ChunkData objects

        Returns:
            Same list with embeddings populated
        """
        if not chunks:
            return []

        texts = [chunk.content for chunk in chunks]

        logger.info(f"Generating embeddings for {len(texts)} chunks")

        # encode() is CPU-bound and blocking; keep it off the event loop
        with phase("ingestion.embedding", chunks=len(texts), model=self.model_name):
            embeddings = await asyncio.to_thread(self._encode, texts, batch_size=self.batch_size)

        # Attach embeddings to chunks
        for chunk, embedding in zip(chunks, embeddings):
            chunk.embedding = embedding.tolist()

        logger.info(f"Generated {len(chunks)} embeddings ({len(embeddings[0])} dimensions)")

        return chunks

    async def embed_query(self, query: str) -> list[float]:
        """
        Generate embedding for a single query.

        Args:
            query: Search query text

        Returns:
            Embedding vector as list of floats
        """
        # NOTE: the instruction prefix below is the convention for the English BGE
        # v1.5 models; BGE-M3's model card says no instruction is needed. Left as-is
        # so retrieval behaviour doesn't change silently; A/B it on the eval set.
        query_with_instruction = f"Represent this query for searching relevant documents: {query}"

        embedding = await asyncio.to_thread(self._encode, query_with_instruction)

        return embedding.tolist()

    def _normalize_vector(self, vector: list[float]) -> list[float]:
        """L2 normalize a vector"""
        norm = np.linalg.norm(vector)
        if norm == 0:
            return vector
        return (np.array(vector) / norm).tolist()
