"""RAG service orchestrating retrieval, generation, and citation extraction"""

import logging
import re
from dataclasses import dataclass, field
from typing import AsyncGenerator, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.tracing import phase
from app.schemas.retrieval import Citation
from app.services.guardrails.safety import GuardrailService
from app.services.ingestion.embedder import EmbeddingService
from app.services.llm.prompts import PromptTemplates
from app.services.llm.provider import QwenProvider
from app.services.retrieval.hybrid_search import HybridSearchService
from app.services.retrieval.reranker import Reranker

logger = logging.getLogger(__name__)

INSUFFICIENT_EVIDENCE_ANSWER = (
    "I don't have enough information in the provided documents to answer this question."
)

_SOURCE_RE = re.compile(r"\[Source (\d+)\]")


class UnsafeInputError(ValueError):
    """The guardrails rejected the user's input"""


@dataclass
class RAGResult:
    """Outcome of one RAG call"""

    answer: str
    citations: list[Citation] = field(default_factory=list)
    token_usage: dict = field(default_factory=dict)
    model: str = ""
    # True when retrieval found nothing relevant and the LLM was not called
    insufficient_evidence: bool = False


class RAGService:
    """
    Pipeline: guardrails -> embed query -> hybrid retrieval -> relevance filter ->
    prompt -> LLM -> citation extraction.

    Query rewriting for follow-ups is done by the caller (see the chat routes),
    which already holds the conversation history.
    """

    def __init__(self, session: AsyncSession):
        self.session = session
        self.embedder = EmbeddingService()
        self.hybrid_search = HybridSearchService(session)
        self.reranker = Reranker()
        self.llm_provider = QwenProvider()
        self.guardrails = GuardrailService()

    # ------------------------------------------------------------------ retrieval

    async def retrieve(
        self,
        query: str,
        organization_id: UUID,
        document_ids: Optional[list[UUID]] = None,
        top_k: int = 5,
        user_id: Optional[UUID] = None,
        vector_weight: Optional[float] = None,
    ) -> list[dict]:
        """
        Hybrid retrieval followed by a relevance filter.

        A result is kept if it has a keyword match (websearch_to_tsquery requires
        the query's terms to appear) or its cosine similarity is at least
        RETRIEVAL_MIN_SIMILARITY. An empty list means "insufficient evidence".
        """
        with phase("rag.query_embedding"):
            query_embedding = await self.embedder.embed_query(query)
        with phase("rag.hybrid_search", top_k=top_k, vector_weight=vector_weight):
            results = await self.hybrid_search.search(
                query=query,
                query_embedding=query_embedding,
                organization_id=organization_id,
                top_k=max(top_k, settings.RERANK_CANDIDATES) if settings.RERANK_ENABLED else top_k,
                document_ids=document_ids,
                user_id=user_id,
                vector_weight=vector_weight,
            )

        kept = [
            r
            for r in results
            if r["keyword_score"] is not None
            or (
                r["vector_score"] is not None
                and r["vector_score"] >= settings.RETRIEVAL_MIN_SIMILARITY
            )
        ]
        if len(kept) < len(results):
            logger.info(
                f"Relevance filter dropped {len(results) - len(kept)} of {len(results)} results"
            )

        if settings.RERANK_ENABLED:
            return await self.reranker.rerank(query, kept, top_k)
        return kept[:top_k]

    # ------------------------------------------------------------------ prompting

    def _build_messages(
        self,
        query: str,
        retrieved: list[dict],
        conversation_history: Optional[list] = None,
    ) -> list[dict]:
        context = PromptTemplates.format_context_chunks(
            chunks=retrieved,
            max_chars=settings.RAG_MAX_CONTEXT_CHARS,
        )
        messages = [{"role": "system", "content": PromptTemplates.SYSTEM_PROMPT}]
        for msg in conversation_history or []:
            if msg.role in ("user", "assistant"):
                messages.append({"role": msg.role, "content": msg.content})
        messages.append(
            {
                "role": "user",
                "content": PromptTemplates.build_user_prompt(context=context, question=query),
            }
        )
        return messages

    # ------------------------------------------------------------------ citations

    def extract_citations(self, answer: str, retrieved: list[dict]) -> list[Citation]:
        """
        Turn "[Source N]" markers in the answer into structured citations.

        N is the 1-based position in the retrieved list. Markers outside that
        range (the model invented a source) are ignored; duplicates collapse.
        """
        citations: list[Citation] = []
        seen: set[int] = set()
        for match in _SOURCE_RE.finditer(answer):
            n = int(match.group(1))
            if n in seen:
                continue
            seen.add(n)
            if not 1 <= n <= len(retrieved):
                logger.warning(
                    f"Answer cites [Source {n}] but only {len(retrieved)} chunks were retrieved"
                )
                continue
            item = retrieved[n - 1]
            chunk = item["chunk"]
            meta = chunk.meta or {}
            citations.append(
                Citation(
                    chunk_id=chunk.id,
                    document_id=chunk.document_id,
                    text=chunk.content[:500],
                    score=item["hybrid_score"],
                    rank=n,
                    filename=meta.get("filename"),
                    chunk_index=chunk.chunk_index,
                )
            )
        return citations

    # ------------------------------------------------------------------ generation

    async def _check_input(self, query: str) -> None:
        """Run input guardrails on the text the user actually typed"""
        safety = await self.guardrails.check_input(query)
        if not safety.is_safe:
            logger.warning(f"Unsafe input rejected: {safety.reason}")
            raise UnsafeInputError(safety.reason or "Input failed safety check")

    async def generate_response(
        self,
        query: str,
        organization_id: UUID,
        document_ids: Optional[list[UUID]] = None,
        top_k: int = 5,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        conversation_history: Optional[list] = None,
        user_id: Optional[UUID] = None,
        original_query: Optional[str] = None,
    ) -> RAGResult:
        """Non-streaming RAG answer with structured citations"""
        # Guard what the user typed, not the LLM-rewritten search query
        await self._check_input(original_query or query)

        retrieved = await self.retrieve(query, organization_id, document_ids, top_k, user_id)
        if not retrieved:
            logger.info("No sufficiently relevant chunks; skipping the LLM call")
            return RAGResult(
                answer=INSUFFICIENT_EVIDENCE_ANSWER,
                model=settings.QWEN_MODEL,
                insufficient_evidence=True,
            )

        # A downloadable demo must remain useful without a personal provider key.
        # In demo mode only, return a transparent extractive answer from the top
        # retrieved passage and retain the normal citation path. Production still
        # requires the configured Qwen provider.
        if settings.ENVIRONMENT.strip().lower() == "demo" and not settings.DASHSCOPE_API_KEY:
            answer = (
                "Demo mode (extractive answer): the most relevant source says: "
                f"{retrieved[0]['chunk'].content[:700]} [Source 1]"
            )
            return RAGResult(
                answer=answer,
                citations=self.extract_citations(answer, retrieved),
                model="local-demo-extractive",
            )

        messages = self._build_messages(query, retrieved, conversation_history)
        logger.info(f"Sending {len(messages)} messages to LLM with {len(retrieved)} context chunks")
        with phase("rag.generation", model=settings.QWEN_MODEL):
            response = await self.llm_provider.generate_with_retry(
                messages, temperature=temperature, max_tokens=max_tokens
            )

        answer = response.content
        if settings.GUARDRAILS_REDACT_OUTPUT_PII:
            answer = self.guardrails.redact_pii(answer)

        return RAGResult(
            answer=answer,
            citations=self.extract_citations(answer, retrieved),
            token_usage=response.token_usage,
            model=response.model,
        )

    async def stream_response(
        self,
        query: str,
        organization_id: UUID,
        document_ids: Optional[list[UUID]] = None,
        top_k: int = 5,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        conversation_history: Optional[list] = None,
        user_id: Optional[UUID] = None,
        original_query: Optional[str] = None,
    ) -> AsyncGenerator[dict, None]:
        """
        Streaming RAG answer. Yields dicts:
          {"type": "token", "data": str}        for each piece of text
          {"type": "citation", "data": dict}    once per citation, after the text
          {"type": "done", "data": dict}        last: insufficient_evidence, model
        Errors are raised, not yielded; the caller turns them into SSE events.
        """
        # Guard what the user typed, not the LLM-rewritten search query
        await self._check_input(original_query or query)

        retrieved = await self.retrieve(query, organization_id, document_ids, top_k, user_id)
        if not retrieved:
            yield {"type": "token", "data": INSUFFICIENT_EVIDENCE_ANSWER}
            yield {
                "type": "done",
                "data": {"insufficient_evidence": True, "model": settings.QWEN_MODEL},
            }
            return

        if settings.ENVIRONMENT.strip().lower() == "demo" and not settings.DASHSCOPE_API_KEY:
            answer = (
                "Demo mode (extractive answer): the most relevant source says: "
                f"{retrieved[0]['chunk'].content[:700]} [Source 1]"
            )
            yield {"type": "token", "data": answer}
            for citation in self.extract_citations(answer, retrieved):
                yield {"type": "citation", "data": citation.model_dump(mode="json")}
            yield {
                "type": "done",
                "data": {"insufficient_evidence": False, "model": "local-demo-extractive"},
            }
            return

        messages = self._build_messages(query, retrieved, conversation_history)

        full = ""
        async for token in self.llm_provider.stream_with_retry(
            messages, temperature=temperature, max_tokens=max_tokens
        ):
            full += token
            yield {"type": "token", "data": token}

        for citation in self.extract_citations(full, retrieved):
            yield {"type": "citation", "data": citation.model_dump(mode="json")}

        yield {
            "type": "done",
            "data": {"insufficient_evidence": False, "model": settings.QWEN_MODEL},
        }
