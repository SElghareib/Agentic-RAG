"""Optional cross-encoder reranking of fused retrieval results"""

import asyncio
import logging
from functools import lru_cache

from app.core.config import settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _load_model(model_name: str, device: str):
    # Imported lazily: sentence-transformers/torch are heavy and only needed when
    # reranking is enabled.
    from sentence_transformers import CrossEncoder

    logger.info(f"Loading reranker model: {model_name} on {device}")
    return CrossEncoder(model_name, device=device)


class Reranker:
    """
    Re-scores (query, chunk) pairs with a cross-encoder and reorders results.

    Off by default (RERANK_ENABLED). Untuned and unevaluated: turn it on, run the
    eval endpoint with and without it, and keep it only if the numbers improve.
    """

    def __init__(self, model=None):
        self._model = model  # injectable for tests

    @property
    def model(self):
        if self._model is None:
            self._model = _load_model(settings.RERANK_MODEL, settings.EMBEDDING_DEVICE)
        return self._model

    async def rerank(self, query: str, items: list[dict], top_n: int) -> list[dict]:
        """Return the top_n items by cross-encoder score; each gains `rerank_score`.

        On any model failure the original order is kept (truncated to top_n).
        """
        if not items:
            return []
        try:
            pairs = [(query, item["content"]) for item in items]
            scores = await asyncio.to_thread(self.model.predict, pairs)
        except Exception as e:
            logger.error(f"Reranking failed, keeping fused order: {e}", exc_info=True)
            return items[:top_n]

        ranked = sorted(zip(items, scores), key=lambda p: float(p[1]), reverse=True)
        out = []
        for item, score in ranked[:top_n]:
            item["rerank_score"] = float(score)
            out.append(item)
        return out
