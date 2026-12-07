"""Evaluation endpoints for running retrieval-quality assessments"""

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_organization_id_from_request
from app.core.database import get_db
from app.evals.runner import EvaluationRunner
from app.models.observability import EvaluationRun
from app.models.user import User
from app.schemas.common import BaseSchema

logger = logging.getLogger(__name__)

router = APIRouter()


class EvalRunRequest(BaseSchema):
    """Request to trigger an evaluation run"""

    dataset_name: str = "default"
    top_k: int = 5


class EvalRunResponse(BaseSchema):
    """Response from an evaluation run"""

    run_id: str
    status: str
    metrics_summary: dict | None = None


class EvalMetricsResponse(BaseSchema):
    """Metrics from the latest run. Null metrics mean no query had relevance labels."""

    hit_rate_at_k: float | None
    precision_at_k: float | None
    mrr: float | None
    total_queries: int
    scored_queries: int


@router.post("/run", response_model=EvalRunResponse)
async def run_evaluation(
    request: EvalRunRequest,
    current_user: User = Depends(get_current_user),
    organization_id: UUID = Depends(get_organization_id_from_request),
    db: AsyncSession = Depends(get_db),
):
    """
    Run the golden dataset through retrieval for this organization's documents.

    Retrieval only: no LLM is called and answer quality is not measured.
    Relevance is judged by phrase match, so the organization must have ingested
    the documents the dataset asks about (for the built-in dataset: this
    project's own README/docs).
    """
    try:
        logger.info(f"Starting evaluation run: {request.dataset_name}")
        data = await EvaluationRunner(db).run_evaluation(
            dataset_name=request.dataset_name,
            organization_id=organization_id,
            top_k=request.top_k,
            user_id=current_user.id,
        )
        summary = data["summary"]

        db.add(
            EvaluationRun(
                run_id=data["run_id"],
                organization_id=organization_id,
                dataset_name=request.dataset_name,
                hit_rate_at_k=summary["hit_rate_at_k"],
                precision_at_k=summary["precision_at_k"],
                mrr=summary["mrr"],
                total_queries=summary["total_queries"],
                successful_queries=summary["scored_queries"],
                latency_stats=summary.get("latency"),
                detailed_results=[
                    {
                        "query_id": r.query_id,
                        "query": r.query,
                        "retrieved_chunk_ids": r.retrieved_chunk_ids,
                        "relevance_flags": r.relevance_flags,
                        "latency_ms": r.latency_ms,
                    }
                    for r in data["results"]
                ],
            )
        )
        await db.commit()

        return EvalRunResponse(run_id=data["run_id"], status="completed", metrics_summary=summary)

    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dataset '{request.dataset_name}' not found",
        )
    except Exception:
        logger.error("Evaluation failed", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Evaluation failed",
        )


@router.get("/metrics", response_model=EvalMetricsResponse)
async def get_latest_metrics(
    current_user: User = Depends(get_current_user),
    organization_id: UUID = Depends(get_organization_id_from_request),
    db: AsyncSession = Depends(get_db),
):
    """Get aggregate metrics from the most recent evaluation run"""
    result = await db.execute(
        select(EvaluationRun)
        .where(EvaluationRun.organization_id == organization_id)
        .order_by(EvaluationRun.created_at.desc())
        .limit(1)
    )
    eval_run = result.scalars().first()

    if not eval_run:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No evaluation runs found. Run an evaluation first.",
        )

    return EvalMetricsResponse(
        hit_rate_at_k=eval_run.hit_rate_at_k,
        precision_at_k=eval_run.precision_at_k,
        mrr=eval_run.mrr,
        total_queries=eval_run.total_queries or 0,
        scored_queries=eval_run.successful_queries or 0,
    )


@router.get("/history")
async def get_evaluation_history(
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    organization_id: UUID = Depends(get_organization_id_from_request),
    db: AsyncSession = Depends(get_db),
):
    """History of evaluation runs, newest first"""
    result = await db.execute(
        select(EvaluationRun)
        .where(EvaluationRun.organization_id == organization_id)
        .order_by(EvaluationRun.created_at.desc())
        .limit(min(max(limit, 1), 100))
    )
    runs = result.scalars().all()

    return {
        "runs": [
            {
                "run_id": run.run_id,
                "created_at": run.created_at,
                "dataset_name": run.dataset_name,
                "hit_rate_at_k": run.hit_rate_at_k,
                "precision_at_k": run.precision_at_k,
                "mrr": run.mrr,
                "total_queries": run.total_queries,
                "scored_queries": run.successful_queries,
            }
            for run in runs
        ],
        "total": len(runs),
    }
