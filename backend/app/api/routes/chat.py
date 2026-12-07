"""Chat endpoints for RAG-powered conversations with streaming support"""

import json
import logging
import time
from typing import AsyncGenerator
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user, get_organization_id_from_request
from app.core.config import settings
from app.core.database import get_db, get_db_context
from app.models.conversation import Conversation
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.generation.rag_service import RAGService, UnsafeInputError
from app.services.llm.provider import LLMError
from app.services.memory.history import ConversationHistoryService
from app.services.memory.query_rewriter import QueryRewriterService

logger = logging.getLogger(__name__)

router = APIRouter()


async def _prepare_conversation(
    history_service: ConversationHistoryService,
    request: ChatRequest,
    user_id: UUID,
    organization_id: UUID,
) -> tuple[Conversation, list]:
    """Load (404 if not the caller's) or create the conversation; return it with recent history."""
    if request.conversation_id:
        conversation = await history_service.get_conversation(
            request.conversation_id, user_id, organization_id
        )
        if not conversation:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found"
            )
        history = await history_service.get_messages(
            conversation.id, limit=settings.MEMORY_WINDOW_SIZE
        )
    else:
        conversation = await history_service.create_conversation(
            user_id=user_id,
            organization_id=organization_id,
            title=request.query[:60],
        )
        history = []
    return conversation, history


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload)}\n\n"


@router.post("/", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    organization_id: UUID = Depends(get_organization_id_from_request),
    db: AsyncSession = Depends(get_db),
):
    """
    Send a message and receive a grounded answer with citations.

    Retrieves context from the organization's documents and answers with Qwen.
    If nothing relevant is found, answers that there isn't enough information
    without calling the LLM (insufficient_evidence=true).
    """
    start_time = time.perf_counter()

    rag_service = RAGService(db)
    history_service = ConversationHistoryService(db)
    rewriter = QueryRewriterService()

    conversation, history = await _prepare_conversation(
        history_service, request, current_user.id, organization_id
    )

    # Rewrite follow-ups into standalone queries (falls back to the original on failure)
    search_query = request.query
    if history:
        search_query = await rewriter.rewrite(query=request.query, conversation_history=history)

    try:
        result = await rag_service.generate_response(
            query=search_query,
            organization_id=organization_id,
            document_ids=request.document_ids,
            top_k=request.top_k,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            conversation_history=history,
            user_id=current_user.id,
            original_query=request.query,
        )
    except UnsafeInputError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Input rejected: {e}")
    except LLMError as e:
        logger.error(f"LLM call failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail="The language model request failed"
        )
    except Exception:
        logger.error("Chat generation failed", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to generate response"
        )

    _, assistant_message = await history_service.add_messages(
        conversation.id,
        [
            {"role": "user", "content": request.query},
            {
                "role": "assistant",
                "content": result.answer,
                "citations": [c.model_dump(mode="json") for c in result.citations],
                "metadata": {
                    "token_usage": result.token_usage,
                    "model": result.model,
                    "search_query": search_query,
                    "insufficient_evidence": result.insufficient_evidence,
                },
            },
        ],
    )

    return ChatResponse(
        answer=result.answer,
        conversation_id=conversation.id,
        message_id=assistant_message.id,
        citations=result.citations,
        model=result.model,
        token_usage=result.token_usage,
        latency_ms=(time.perf_counter() - start_time) * 1000,
        insufficient_evidence=result.insufficient_evidence,
    )


@router.post("/stream")
async def chat_stream(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    organization_id: UUID = Depends(get_organization_id_from_request),
):
    """
    Stream a RAG answer as Server-Sent Events.

    Events (JSON in `data:`): start {conversation_id}, token {data}, citation {data},
    end {message_id, latency_ms, citations_count, insufficient_evidence}, error {data}.
    """
    # The stream outlives this function, so it opens its own session instead of
    # using a request-scoped dependency (which may be closed before streaming ends).
    user_id = current_user.id

    async def generate_stream() -> AsyncGenerator[str, None]:
        start_time = time.perf_counter()
        try:
            async with get_db_context() as db:
                history_service = ConversationHistoryService(db)
                try:
                    conversation, history = await _prepare_conversation(
                        history_service, request, user_id, organization_id
                    )
                except HTTPException as e:
                    yield _sse({"type": "error", "data": e.detail})
                    return

                yield _sse({"type": "start", "conversation_id": str(conversation.id)})

                search_query = request.query
                if history:
                    search_query = await QueryRewriterService().rewrite(
                        query=request.query, conversation_history=history
                    )

                full_answer = ""
                citations: list[dict] = []
                insufficient = False

                async for event in RAGService(db).stream_response(
                    query=search_query,
                    organization_id=organization_id,
                    document_ids=request.document_ids,
                    top_k=request.top_k,
                    temperature=request.temperature,
                    max_tokens=request.max_tokens,
                    conversation_history=history,
                    user_id=user_id,
                    original_query=request.query,
                ):
                    if event["type"] == "token":
                        full_answer += event["data"]
                        yield _sse({"type": "token", "data": event["data"]})
                    elif event["type"] == "citation":
                        citations.append(event["data"])
                        yield _sse({"type": "citation", "data": event["data"]})
                    elif event["type"] == "done":
                        insufficient = event["data"]["insufficient_evidence"]

                _, assistant_message = await history_service.add_messages(
                    conversation.id,
                    [
                        {"role": "user", "content": request.query},
                        {
                            "role": "assistant",
                            "content": full_answer,
                            "citations": citations,
                            "metadata": {
                                "search_query": search_query,
                                "insufficient_evidence": insufficient,
                            },
                        },
                    ],
                )
                await db.commit()  # persist before announcing the end of the stream

                yield _sse(
                    {
                        "type": "end",
                        "message_id": str(assistant_message.id),
                        "latency_ms": (time.perf_counter() - start_time) * 1000,
                        "citations_count": len(citations),
                        "insufficient_evidence": insufficient,
                    }
                )
        except UnsafeInputError as e:
            yield _sse({"type": "error", "data": f"Input rejected: {e}"})
        except LLMError as e:
            logger.error(f"LLM stream failed: {e}")
            yield _sse({"type": "error", "data": "The language model request failed"})
        except Exception:
            logger.error("Stream error", exc_info=True)
            yield _sse({"type": "error", "data": "Failed to generate response"})

    return StreamingResponse(
        generate_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
