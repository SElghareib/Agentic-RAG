"""Run the 50-question retrieval benchmark against a temporary corpus organization.

Usage (from backend/):
    python -m scripts.benchmark_retrieval --weights 0,0.5,1 --output evals/latest.json

No LLM calls are made. The temporary organization and its documents are removed
in a finally block. BGE-M3 must be available locally or downloadable from Hugging Face.
"""

import argparse
import asyncio
import hashlib
import json
import logging
import time
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from sqlalchemy import delete

import app.models  # noqa: F401 - register relationships
from app.core.config import settings
from app.core.database import async_session_maker, engine
from app.evals.runner import EvaluationRunner
from app.models.chunk import Chunk
from app.models.document import Document, DocumentStatus, DocumentVisibility
from app.models.user import Organization
from app.services.ingestion.chunker import TextChunker
from app.services.ingestion.embedder import EmbeddingService

logger = logging.getLogger(__name__)


def percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(int(len(ordered) * fraction), len(ordered) - 1)
    return ordered[index]


async def ingest_corpus(organization_id) -> int:
    corpus = Path(__file__).resolve().parents[1] / "evals" / "corpus"
    embedder = EmbeddingService()
    chunk_count = 0
    async with async_session_maker() as session:
        for path in sorted(corpus.glob("*.md")):
            raw = path.read_text(encoding="utf-8")
            chunks = await TextChunker(
                chunk_size=settings.CHUNK_SIZE, chunk_overlap=settings.CHUNK_OVERLAP
            ).chunk(raw, path.name)
            chunks = await embedder.embed_batch(chunks)
            document = Document(
                organization_id=organization_id,
                filename=path.name,
                file_hash=hashlib.sha256(path.read_bytes()).hexdigest(),
                mime_type="text/markdown",
                file_size_bytes=path.stat().st_size,
                status=DocumentStatus.READY,
                visibility=DocumentVisibility.ORGANIZATION,
                chunk_count=len(chunks),
            )
            session.add(document)
            await session.flush()
            for index, chunk in enumerate(chunks):
                session.add(
                    Chunk(
                        document_id=document.id,
                        organization_id=organization_id,
                        chunk_index=index,
                        content=chunk.content,
                        meta=chunk.metadata,
                        embedding=chunk.embedding,
                    )
                )
            chunk_count += len(chunks)
        await session.commit()
    return chunk_count


async def run(weights: list[float], top_k: int, fake_embeddings: bool = False) -> dict:
    if fake_embeddings:
        use_fake_embeddings()
    organization_id = uuid4()
    started = time.perf_counter()
    try:
        async with async_session_maker() as session:
            session.add(Organization(id=organization_id, name=f"benchmark-{organization_id}"))
            await session.commit()
        chunk_count = await ingest_corpus(organization_id)
        runs = []
        async with async_session_maker() as session:
            for weight in weights:
                logger.info("Benchmarking vector weight %.2f", weight)
                result = await EvaluationRunner(session).run_evaluation(
                    organization_id=organization_id, top_k=top_k, vector_weight=weight
                )
                latencies = [item.latency_ms for item in result["results"]]
                result["summary"]["latency"].update(
                    {
                        "p50_ms": percentile(latencies, 0.50),
                        "p95_ms": percentile(latencies, 0.95),
                    }
                )
                result["summary"]["vector_weight"] = weight
                result["results"] = [asdict(item) for item in result["results"]]
                runs.append(result)
        return {
            "dataset": "evals/dataset.json",
            "corpus_documents": 8,
            "corpus_chunks": chunk_count,
            "top_k": top_k,
            "embedding_model": settings.EMBEDDING_MODEL,
            "embedding_mode": "deterministic-test" if fake_embeddings else "bge-m3",
            "total_seconds": time.perf_counter() - started,
            "runs": runs,
        }
    finally:
        async with async_session_maker() as session:
            await session.execute(delete(Organization).where(Organization.id == organization_id))
            await session.commit()
        await engine.dispose()


def use_fake_embeddings() -> None:
    """Validate benchmark plumbing without downloading a multi-GB model."""
    import math

    def vector(text: str) -> list[float]:
        seed = sum((index + 1) * ord(char) for index, char in enumerate(text))
        values = [math.sin(seed + index) for index in range(settings.EMBEDDING_DIMENSION)]
        norm = math.sqrt(sum(value * value for value in values))
        return [value / norm for value in values]

    async def embed_batch(self, chunks):
        for chunk in chunks:
            chunk.embedding = vector(chunk.content)
        return chunks

    async def embed_query(self, query):
        return vector(query)

    EmbeddingService.embed_batch = embed_batch
    EmbeddingService.embed_query = embed_query


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", default="0,0.5,1", help="Comma-separated vector weights")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--output", default="evals/latest.json")
    parser.add_argument(
        "--fake-embeddings",
        action="store_true",
        help="Validate benchmark plumbing with deterministic vectors; not a quality result",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    weights = [float(value) for value in args.weights.split(",")]
    if any(weight < 0 or weight > 1 for weight in weights):
        parser.error("weights must be between 0 and 1")
    report = asyncio.run(run(weights, args.top_k, args.fake_embeddings))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for benchmark_run in report["runs"]:
        summary = benchmark_run["summary"]
        print(
            f"weight={summary['vector_weight']:.2f} "
            f"hit@{summary['k']}={summary['hit_rate_at_k']:.3f} "
            f"precision@{summary['k']}={summary['precision_at_k']:.3f} "
            f"mrr={summary['mrr']:.3f} "
            f"p50={summary['latency']['p50_ms']:.1f}ms "
            f"p95={summary['latency']['p95_ms']:.1f}ms"
        )
    print(f"Report: {output}")


if __name__ == "__main__":
    main()
