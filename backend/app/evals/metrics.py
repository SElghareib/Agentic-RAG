"""Evaluation metrics for RAG system performance"""

import logging
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class RetrievalMetrics:
    """Information Retrieval metrics"""

    recall_at_k: dict[int, float] = field(default_factory=dict)
    precision_at_k: dict[int, float] = field(default_factory=dict)
    mrr: float = 0.0  # Mean Reciprocal Rank
    ndcg: float = 0.0  # declared but not computed anywhere


@dataclass
class GenerationMetrics:
    """LLM generation quality metrics (declared only: nothing computes these yet)"""

    relevance_score: float = 0.0  # 1-5 scale
    groundedness_score: float = 0.0  # 1-5 scale
    citation_accuracy: float = 0.0  # 1-5 scale
    hallucination_rate: float = 0.0  # Percentage of unsupported claims


@dataclass
class EvalResult:
    """Complete evaluation result for a single query"""

    query_id: str
    query: str
    expected_answer: str
    ground_truth_chunk_ids: list[str]

    # Retrieval results
    retrieved_chunk_ids: list[str]
    # Per-rank relevance per `relevant_phrases`; None when the query has no labels
    relevance_flags: Optional[list[bool]] = None
    retrieval_metrics: Optional[RetrievalMetrics] = None

    # Generation results
    generated_answer: str = ""
    generation_metrics: Optional[GenerationMetrics] = None

    # Metadata
    latency_ms: float = 0.0
    token_usage: dict = field(default_factory=dict)
    category: str = "answerable"


def calculate_recall_at_k(retrieved: list[str], ground_truth: list[str], k: int) -> float:
    """Calculate Recall@K: fraction of relevant items retrieved in top-K"""
    if not ground_truth:
        return 0.0

    top_k = retrieved[:k]
    relevant_retrieved = len(set(top_k) & set(ground_truth))

    return relevant_retrieved / len(ground_truth)


def calculate_precision_at_k(retrieved: list[str], ground_truth: list[str], k: int) -> float:
    """Calculate Precision@K: fraction of retrieved items that are relevant"""
    if not retrieved:
        return 0.0

    top_k = retrieved[:k]
    relevant_retrieved = len(set(top_k) & set(ground_truth))

    return relevant_retrieved / len(top_k)


def calculate_mrr(retrieved: list[str], ground_truth: list[str]) -> float:
    """Calculate Mean Reciprocal Rank (MRR)"""
    for rank, chunk_id in enumerate(retrieved, start=1):
        if chunk_id in ground_truth:
            return 1.0 / rank

    return 0.0


def compute_retrieval_metrics(
    retrieved: list[str],
    ground_truth: list[str],
    k_values: list[int] = None,
) -> RetrievalMetrics:
    """Compute all retrieval metrics for a query"""
    if k_values is None:
        k_values = [1, 3, 5, 10]

    metrics = RetrievalMetrics()

    for k in k_values:
        metrics.recall_at_k[k] = calculate_recall_at_k(retrieved, ground_truth, k)
        metrics.precision_at_k[k] = calculate_precision_at_k(retrieved, ground_truth, k)

    metrics.mrr = calculate_mrr(retrieved, ground_truth)

    return metrics


# --- Phrase-based relevance -------------------------------------------------
#
# Chunk IDs are generated at ingestion time, so a static dataset can't list them.
# Instead each dataset query lists `relevant_phrases`; a retrieved chunk counts as
# relevant if its text contains any of them (case-insensitive). This measures
# "did retrieval surface a chunk that mentions the thing", not answer quality.


def relevance_flags(chunk_texts: list[str], relevant_phrases: list[str]) -> list[bool]:
    """For each retrieved chunk (in rank order): does it contain a relevant phrase?"""
    phrases = [p.lower() for p in relevant_phrases if p.strip()]
    return [any(p in text.lower() for p in phrases) for text in chunk_texts]


def hit_at_k(flags: list[bool], k: int) -> float:
    """1.0 if any of the top-k results is relevant, else 0.0"""
    return 1.0 if any(flags[:k]) else 0.0


def precision_from_flags(flags: list[bool], k: int) -> float:
    top = flags[:k]
    return sum(top) / len(top) if top else 0.0


def reciprocal_rank(flags: list[bool]) -> float:
    for rank, relevant in enumerate(flags, start=1):
        if relevant:
            return 1.0 / rank
    return 0.0


def aggregate_metrics(results: list["EvalResult"], k: int) -> dict:
    """
    Average per-query metrics over queries that have relevance labels.

    Queries without `relevant_phrases` are counted in `skipped_queries` and left
    out of the averages (a query with no labels would otherwise score 0 and drag
    the numbers down, or be silently counted as a pass).
    """
    scored = [r for r in results if r.relevance_flags is not None]
    summary: dict = {
        "k": k,
        "total_queries": len(results),
        "scored_queries": len(scored),
        "skipped_queries": len(results) - len(scored),
        "hit_rate_at_k": None,
        "precision_at_k": None,
        "mrr": None,
    }
    no_answer = [r for r in results if r.category == "no_answer"]
    summary["no_answer_queries"] = len(no_answer)
    summary["abstention_rate"] = (
        sum(not r.retrieved_chunk_ids for r in no_answer) / len(no_answer) if no_answer else None
    )
    summary["false_evidence_rate"] = (
        sum(bool(r.retrieved_chunk_ids) for r in no_answer) / len(no_answer) if no_answer else None
    )
    if scored:
        n = len(scored)
        summary["hit_rate_at_k"] = sum(hit_at_k(r.relevance_flags, k) for r in scored) / n
        summary["precision_at_k"] = (
            sum(precision_from_flags(r.relevance_flags, k) for r in scored) / n
        )
        summary["mrr"] = sum(reciprocal_rank(r.relevance_flags) for r in scored) / n
    return summary
