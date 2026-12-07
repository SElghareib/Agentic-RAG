"""Retrieval evaluation runner

Measures retrieval only (no LLM call, so it needs no API key and costs nothing).
Answer quality, groundedness and citation accuracy are NOT measured.
"""

import json
import logging
import time
from pathlib import Path
from typing import Optional
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.evals.metrics import EvalResult, aggregate_metrics, relevance_flags
from app.services.generation.rag_service import RAGService

logger = logging.getLogger(__name__)


class EvaluationRunner:
    """
    Runs the golden dataset through the production retrieval path
    (embed -> hybrid search -> relevance filter) and scores it.

    A dataset item looks like:
        {"id": "q1", "query": "...", "expected_answer": "...",
         "relevant_phrases": ["reciprocal rank fusion", "rrf"]}
    Items without `relevant_phrases` are reported as skipped, not scored.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.rag_service = RAGService(session)

    async def load_dataset(self, dataset_name: str = "default") -> list[dict]:
        """Load the built-in golden dataset (only "default" exists)"""
        if dataset_name != "default":
            raise FileNotFoundError(f"Unknown dataset: {dataset_name}")
        path = Path(__file__).parent / "dataset.json"
        if not path.exists():
            raise FileNotFoundError(f"Dataset not found: {path}")
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        logger.info(f"Loaded {len(data)} evaluation queries from {path}")
        return data

    async def evaluate_query(
        self,
        item: dict,
        organization_id: UUID,
        top_k: int,
        user_id: Optional[UUID] = None,
        vector_weight: Optional[float] = None,
    ) -> EvalResult:
        query = item["query"]
        phrases = item.get("relevant_phrases") or []

        start = time.perf_counter()
        retrieved = await self.rag_service.retrieve(
            query, organization_id, top_k=top_k, user_id=user_id, vector_weight=vector_weight
        )
        latency_ms = (time.perf_counter() - start) * 1000

        return EvalResult(
            query_id=item.get("id", "unknown"),
            query=query,
            expected_answer=item.get("expected_answer", ""),
            ground_truth_chunk_ids=[],
            retrieved_chunk_ids=[str(r["chunk"].id) for r in retrieved],
            relevance_flags=(
                relevance_flags([r["content"] for r in retrieved], phrases) if phrases else None
            ),
            latency_ms=latency_ms,
            category=item.get("category", "answerable"),
        )

    async def run_evaluation(
        self,
        dataset_name: str = "default",
        organization_id: Optional[UUID] = None,
        top_k: int = 5,
        user_id: Optional[UUID] = None,
        vector_weight: Optional[float] = None,
    ) -> dict:
        """Run every dataset query; returns {"run_id", "results", "summary"}"""
        run_id = str(uuid4())
        dataset = await self.load_dataset(dataset_name)

        results = []
        for i, item in enumerate(dataset, start=1):
            logger.info(f"Evaluating query {i}/{len(dataset)}")
            results.append(
                await self.evaluate_query(item, organization_id, top_k, user_id, vector_weight)
            )

        return {
            "run_id": run_id,
            "results": results,
            "summary": self.generate_report(results, top_k),
        }

    def generate_report(self, results: list[EvalResult], k: int) -> dict:
        summary = aggregate_metrics(results, k)
        latencies = [r.latency_ms for r in results]
        if latencies:
            summary["latency"] = {
                "avg_ms": sum(latencies) / len(latencies),
                "min_ms": min(latencies),
                "max_ms": max(latencies),
            }
        return summary
