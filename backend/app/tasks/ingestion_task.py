"""Document ingestion tasks for async processing"""

import asyncio
import logging
import math
import os
import uuid

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401  (registers every model so relationship() strings resolve)
from app.core.config import settings
from app.models.chunk import Chunk
from app.models.document import Document, DocumentStatus
from app.services.ingestion.chunker import TextChunker
from app.services.ingestion.embedder import EmbeddingService
from app.services.ingestion.parser import DocumentParser
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)

MAX_RETRIES = 3


class PermanentIngestionError(Exception):
    """The document can never be ingested (missing file, no text, ...); don't retry"""


def _compute_norm(embedding: list[float]) -> float:
    """Compute L2 norm of embedding vector"""
    return math.sqrt(sum(x * x for x in embedding))


def _session_factory():
    """
    Fresh engine + session factory for one task run.

    Each task runs in its own asyncio.run() event loop. asyncpg connections are bound
    to the loop that opened them, so the API's pooled engine can't be reused here;
    NullPool opens (and closes) a connection per use instead.
    """
    engine = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
    return engine, async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def _set_status(
    document_id: uuid.UUID, status: str, error: str | None, chunk_count: int | None = None
) -> None:
    engine, factory = _session_factory()
    try:
        async with factory() as session:
            doc = await session.get(Document, document_id)
            if doc:
                doc.status = status
                doc.error_message = error
                if chunk_count is not None:
                    doc.chunk_count = chunk_count
                await session.commit()
    finally:
        await engine.dispose()


async def _process_document(document_id: str, file_path: str, organization_id: str) -> dict:
    doc_uuid = uuid.UUID(document_id)
    org_uuid = uuid.UUID(organization_id)

    engine, factory = _session_factory()
    try:
        async with factory() as session:
            doc = await session.get(Document, doc_uuid)
            if not doc:
                raise PermanentIngestionError(f"Document {document_id} not found")
            if doc.organization_id != org_uuid:
                raise PermanentIngestionError("Document does not belong to this organization")

            filename, mime_type = doc.filename, doc.mime_type
            doc.status = DocumentStatus.PROCESSING
            await session.commit()

            logger.info(f"Processing document: {filename}")

            if not os.path.exists(file_path):
                raise PermanentIngestionError(f"Uploaded file not found: {file_path}")

            # Step 1: parse
            try:
                raw_text = await DocumentParser().parse(file_path, mime_type)
            except Exception as exc:  # corrupt / encrypted / unreadable file
                raise PermanentIngestionError(f"Could not parse document: {exc}") from exc
            if not raw_text or not raw_text.strip():
                raise PermanentIngestionError("Document contains no extractable text")

            # Step 2: chunk
            chunks_data = await TextChunker(
                chunk_size=settings.CHUNK_SIZE,
                chunk_overlap=settings.CHUNK_OVERLAP,
            ).chunk(raw_text, filename)
            if not chunks_data:
                raise PermanentIngestionError("Document produced no chunks")
            logger.info(f"Created {len(chunks_data)} chunks")

            # Step 3: embed
            embedded = await EmbeddingService().embed_batch(chunks_data)

            # Step 4: store. Delete first so a retry or reprocess never leaves
            # duplicate or half-written chunks; delete + insert + status update
            # commit in one transaction.
            await session.execute(delete(Chunk).where(Chunk.document_id == doc_uuid))
            for idx, cd in enumerate(embedded):
                session.add(
                    Chunk(
                        document_id=doc_uuid,
                        organization_id=org_uuid,
                        chunk_index=idx,
                        content=cd.content,
                        meta=cd.metadata,
                        embedding=cd.embedding,
                        embedding_norm=_compute_norm(cd.embedding),
                    )
                )

            doc.chunk_count = len(embedded)
            doc.status = DocumentStatus.READY
            doc.error_message = None
            await session.commit()

            logger.info(f"Successfully processed document {document_id}")
            return {
                "document_id": document_id,
                "chunk_count": len(embedded),
                "status": DocumentStatus.READY,
            }
    finally:
        await engine.dispose()


@celery_app.task(bind=True, max_retries=MAX_RETRIES)
def process_document_task(self, document_id: str, file_path: str, organization_id: str) -> dict:
    """
    Celery task: parse -> chunk -> embed -> store one document.

    Celery tasks must be plain functions, so the async pipeline runs under
    asyncio.run(). Idempotent: re-running replaces the document's chunks.
    Transient failures retry with exponential backoff; permanent ones
    (missing file, no text) mark the document FAILED immediately.
    """
    try:
        return asyncio.run(_process_document(document_id, file_path, organization_id))
    except PermanentIngestionError as exc:
        logger.error(f"Permanent failure for document {document_id}: {exc}")
        asyncio.run(_set_status(uuid.UUID(document_id), DocumentStatus.FAILED, str(exc)))
        return {"document_id": document_id, "status": DocumentStatus.FAILED, "error": str(exc)}
    except Exception as exc:
        final = self.request.retries >= self.max_retries
        logger.error(
            f"Error processing document {document_id} (attempt {self.request.retries + 1}): {exc}"
        )
        # Stay "processing" while retries remain so the UI doesn't flip to failed and back
        asyncio.run(
            _set_status(
                uuid.UUID(document_id),
                DocumentStatus.FAILED if final else DocumentStatus.PROCESSING,
                str(exc),
            )
        )
        if final:
            raise
        raise self.retry(exc=exc, countdown=60 * (2**self.request.retries))
