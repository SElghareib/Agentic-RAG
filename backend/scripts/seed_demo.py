"""Seed shared demo users, searchable policy documents and cited sample chats.

This command is deliberately explicit. It writes directly to the application
schema but uses the same chunker, embedding service and hybrid retriever as
regular uploads and questions. It does not call the LLM or the Celery queue.
"""

from __future__ import annotations

import hashlib
import math
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import async_session_maker
from app.core.security import get_password_hash
from app.models import (
    Chunk,
    Conversation,
    Document,
    Message,
    Organization,
    OrganizationMember,
    User,
)
from app.models.document import DocumentStatus, DocumentVisibility
from app.schemas.retrieval import Citation
from app.services.ingestion.chunker import TextChunker
from app.services.ingestion.embedder import EmbeddingService
from app.services.retrieval.hybrid_search import HybridSearchService

DEMO_ORGANIZATION_ID = UUID("00000000-0000-0000-0000-000000000001")
DEMO_ORGANIZATION_NAME = "Platform Demo Workspace"
DEMO_CONVERSATION_TITLE = "Demo: Operations policy walkthrough"
DEMO_SEED_VERSION = 1

ADMIN_EMAIL = "admin@nexus.dev"
OPERATOR_EMAIL = "operator@nexus.dev"
VIEWER_EMAIL = "viewer@nexus.dev"

DEMO_DOCUMENTS = (
    {
        "filename": "demo_returns_and_refunds.md",
        "content": """# Returns and refunds

Customers may request a return for an unused item within 30 calendar days of confirmed delivery. The item must be in its original packaging and include the order reference. Items marked final sale are not eligible for a standard return. Opened or damaged goods require an inspection before a return decision is made.

After the returned item is received and inspection is approved, the refund is issued to the original payment method within 5 business days. The refund record must reference the original order and the inspection outcome. Support should not promise an instant bank settlement because the payment provider may take additional time to post the credit.

For a missing, incorrect, or damaged item, request the order reference and clear photographs of the parcel and item. Keep the case open until the evidence has been attached to the order record.
""",
    },
    {
        "filename": "demo_fulfilment_and_delivery.md",
        "content": """# Fulfilment and delivery

A paid order with reserved inventory should enter picking promptly. The warehouse target is to complete picking and packing within one business day after payment confirmation and inventory reservation. Standard domestic delivery typically takes 2 to 5 business days from dispatch. These are operating targets, not a guarantee of a carrier delivery appointment.

A carrier tracking record with no new scan for 48 hours is a delayed-shipment exception. Operations should verify the carrier reference, open a carrier trace, record the case in the order timeline, and notify the customer that an investigation is underway. If there is still no movement after 72 hours, escalate the exception to the operations lead for a replacement or refund decision.

Do not mark an order delivered based only on an internal dispatch event. Use the carrier's delivery confirmation and retain the tracking reference as evidence.
""",
    },
    {
        "filename": "demo_order_exception_playbook.md",
        "content": """# Order exception playbook

When an order is held for address verification, keep the order in its current held state. Compare the submitted address with the customer's latest confirmed details, record the discrepancy, and request clarification where needed. Do not edit the shipping destination or release the hold based on an unverified message.

For a damaged parcel, preserve the carrier reference, delivery scan, customer photographs, and the condition of the packaging. For a missing parcel, verify the delivery scan and the carrier's proof of delivery before deciding whether a replacement or refund is appropriate.

Every exception investigation should leave a factual note. Identify what was checked, which evidence supports the conclusion, and what remains unresolved. If evidence is incomplete, state that clearly instead of treating an assumption as a confirmed fact.
""",
    },
    {
        "filename": "demo_access_and_approval_controls.md",
        "content": """# Access and approval controls

The organization owner manages the workspace and can review governed actions. Administrators can manage operational work and review requests, subject to the rule that an administrator cannot approve their own request. Members can use organization-shared documents and ask questions. A document marked private remains available only to its uploader and is not included in organization-wide retrieval.

A grounded answer should retain the source passages that support it. A citation is evidence for review, not automatic authorization to perform a business action. Protected changes must remain behind the application's authorization and approval rules.

For an order cancellation, verify the current order state, the customer's request, the relevant policy, and any carrier or payment evidence. The system must stop at the human approval boundary before a protected write. Missing or conflicting evidence should be escalated rather than guessed.
""",
    },
)

DEMO_QUESTIONS = (
    {
        "question": "What is the return window for an unused item?",
        "answer": (
            "An unused item may be returned within 30 calendar days of confirmed delivery. "
            "It must be in its original packaging and include the order reference. "
            "A standard return does not apply to final-sale items. [Source 1]"
        ),
        "filename": "demo_returns_and_refunds.md",
    },
    {
        "question": "How soon should a standard order be dispatched after payment?",
        "answer": (
            "The warehouse target is to finish picking and packing within one business day "
            "after payment confirmation and inventory reservation. Standard domestic delivery "
            "typically takes 2 to 5 business days after dispatch. [Source 1]"
        ),
        "filename": "demo_fulfilment_and_delivery.md",
    },
    {
        "question": "What should operations do when carrier tracking has no scan for 48 hours?",
        "answer": (
            "Treat the shipment as a delayed-shipment exception. Verify the carrier reference, "
            "open a carrier trace, record the case in the order timeline, and notify the customer. "
            "Escalate to the operations lead if there is still no movement after 72 hours. [Source 1]"
        ),
        "filename": "demo_fulfilment_and_delivery.md",
    },
    {
        "question": "What evidence should be checked before cancelling an order because of an address mismatch?",
        "answer": (
            "Keep the address-verification hold in place until the submitted address is compared "
            "with the customer's latest confirmed details. Record the discrepancy and obtain "
            "clarification. Also verify the current order state and any relevant carrier or payment "
            "evidence. A protected cancellation still requires the application's human approval "
            "boundary. [Source 1]"
        ),
        "filename": "demo_order_exception_playbook.md",
    },
    {
        "question": "Can private uploads be included in organization-wide knowledge search?",
        "answer": (
            "No. Retrieval should include organization-shared documents only. A document marked "
            "private remains available only to its uploader and is excluded from organization-wide "
            "retrieval. [Source 1]"
        ),
        "filename": "demo_access_and_approval_controls.md",
    },
)


async def _ensure_user(
    db: AsyncSession,
    *,
    email: str,
    full_name: str,
    password: str,
) -> tuple[User, bool]:
    normalized = email.strip().casefold()
    result = await db.execute(select(User).where(func.lower(User.email) == normalized))
    user = result.scalar_one_or_none()
    if user is not None:
        # These addresses are reserved demo identities. Reconcile their password
        # on each demo seed so all project databases accept the same credentials.
        user.hashed_password = get_password_hash(password)
        user.full_name = full_name
        user.is_active = True
        return user, False

    user = User(
        id=uuid4(),
        email=normalized,
        full_name=full_name,
        hashed_password=get_password_hash(password),
        is_active=True,
        is_superuser=False,
    )
    db.add(user)
    await db.flush()
    return user, True


async def _get_or_create_organization(db: AsyncSession) -> Organization:
    organization = await db.get(Organization, DEMO_ORGANIZATION_ID)
    if organization is not None:
        if organization.name != DEMO_ORGANIZATION_NAME:
            raise RuntimeError(
                f"Reserved demo organization UUID is already used by {organization.name!r}"
            )
        return organization

    result = await db.execute(
        select(Organization).where(Organization.name == DEMO_ORGANIZATION_NAME)
    )
    organization = result.scalar_one_or_none()
    if organization is not None:
        return organization

    organization = Organization(
        id=DEMO_ORGANIZATION_ID,
        name=DEMO_ORGANIZATION_NAME,
    )
    db.add(organization)
    await db.flush()
    return organization


async def _ensure_membership(
    db: AsyncSession,
    *,
    organization_id: UUID,
    user_id: UUID,
    role: str,
) -> None:
    result = await db.execute(
        select(OrganizationMember).where(
            OrganizationMember.organization_id == organization_id,
            OrganizationMember.user_id == user_id,
        )
    )
    membership = result.scalar_one_or_none()
    if membership is None:
        db.add(
            OrganizationMember(
                organization_id=organization_id,
                user_id=user_id,
                role=role,
            )
        )
    elif membership.role != role:
        # These accounts are reserved portfolio demo identities. Keep only their
        # membership in this demo organization aligned with the documented roles.
        membership.role = role


async def _seed_documents(
    db: AsyncSession,
    organization: Organization,
    uploaded_by: User,
    embedder: EmbeddingService,
) -> tuple[dict[str, Document], int]:
    chunker = TextChunker(
        chunk_size=settings.CHUNK_SIZE,
        chunk_overlap=settings.CHUNK_OVERLAP,
    )
    documents: dict[str, Document] = {}
    documents_to_index: list[tuple[Document, list]] = []
    documents_created = 0

    for fixture in DEMO_DOCUMENTS:
        content = fixture["content"].strip()
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        result = await db.execute(
            select(Document).where(
                Document.organization_id == organization.id,
                Document.filename == fixture["filename"],
            )
        )
        document = result.scalar_one_or_none()

        if document is None:
            document = Document(
                id=uuid4(),
                organization_id=organization.id,
                uploaded_by=uploaded_by.id,
                filename=fixture["filename"],
                file_hash=digest,
                mime_type="text/markdown",
                file_size_bytes=len(content.encode("utf-8")),
                chunk_count=0,
                status=DocumentStatus.PROCESSING,
                visibility=DocumentVisibility.ORGANIZATION,
                meta={"demo_seed_version": DEMO_SEED_VERSION},
            )
            db.add(document)
            await db.flush()
            documents_created += 1
        elif document.file_hash != digest:
            raise RuntimeError(
                f"Demo filename already exists with different content: {fixture['filename']}"
            )

        chunk_result = await db.execute(
            select(Chunk).where(Chunk.document_id == document.id).order_by(Chunk.chunk_index)
        )
        existing_chunks = list(chunk_result.scalars().all())
        if (
            document.status == DocumentStatus.READY
            and existing_chunks
            and all(chunk.embedding is not None for chunk in existing_chunks)
        ):
            documents[fixture["filename"]] = document
            continue

        # Repair a previously interrupted demo seed without touching other files.
        if existing_chunks:
            await db.execute(delete(Chunk).where(Chunk.document_id == document.id))

        chunk_data = await chunker.chunk(content, filename=fixture["filename"])
        if not chunk_data:
            raise RuntimeError(f"Demo source produced no chunks: {fixture['filename']}")
        documents_to_index.append((document, chunk_data))
        documents[fixture["filename"]] = document

    all_chunks = [chunk for _, chunks in documents_to_index for chunk in chunks]
    if all_chunks:
        await embedder.embed_batch(all_chunks)

        for document, chunks in documents_to_index:
            for chunk_data in chunks:
                embedding = chunk_data.embedding
                if embedding is None:
                    raise RuntimeError(f"Embedding was not produced for {document.filename}")
                norm = math.sqrt(sum(value * value for value in embedding))
                db.add(
                    Chunk(
                        id=uuid4(),
                        document_id=document.id,
                        organization_id=organization.id,
                        chunk_index=int(chunk_data.metadata["chunk_index"]),
                        content=chunk_data.content,
                        meta=chunk_data.metadata,
                        embedding=embedding,
                        embedding_norm=norm,
                    )
                )
            document.chunk_count = len(chunks)
            document.status = DocumentStatus.READY
            document.error_message = None

        await db.flush()

    return documents, documents_created


async def _retrieve_citations(
    db: AsyncSession,
    *,
    query: str,
    organization_id: UUID,
    document: Document,
    embedder: EmbeddingService,
) -> list[dict]:
    query_embedding = await embedder.embed_query(query)
    rows = await HybridSearchService(db).search(
        query=query,
        query_embedding=query_embedding,
        organization_id=organization_id,
        top_k=3,
        document_ids=[document.id],
        organization_only=True,
    )
    citations = []
    for rank, row in enumerate(rows, start=1):
        chunk = row["chunk"]
        citations.append(
            Citation(
                chunk_id=chunk.id,
                document_id=chunk.document_id,
                text=chunk.content[:1200],
                score=float(row["hybrid_score"]),
                rank=rank,
                filename=document.filename,
                chunk_index=chunk.chunk_index,
            ).model_dump(mode="json")
        )
    if not citations:
        raise RuntimeError(f"Demo question did not retrieve evidence: {query}")
    return citations


async def _seed_conversation(
    db: AsyncSession,
    *,
    user: User,
    organization: Organization,
    question_answers: list[dict],
) -> bool:
    result = await db.execute(
        select(Conversation).where(
            Conversation.organization_id == organization.id,
            Conversation.user_id == user.id,
            Conversation.title == DEMO_CONVERSATION_TITLE,
        )
    )
    conversation = result.scalar_one_or_none()
    if conversation is not None:
        count_result = await db.execute(
            select(func.count())
            .select_from(Message)
            .where(Message.conversation_id == conversation.id)
        )
        message_count = int(count_result.scalar_one())
        if message_count == len(question_answers) * 2:
            return False
        if message_count != 0:
            raise RuntimeError(
                f"Demo conversation exists but is incomplete for {user.email}; "
                "it was left untouched."
            )
    else:
        conversation = Conversation(
            id=uuid4(),
            organization_id=organization.id,
            user_id=user.id,
            title=DEMO_CONVERSATION_TITLE,
            meta={"demo_seed_version": DEMO_SEED_VERSION},
        )
        db.add(conversation)
        await db.flush()

    start = datetime.now(UTC) - timedelta(minutes=len(question_answers) * 2)
    for index, qa in enumerate(question_answers):
        asked_at = start + timedelta(minutes=index * 2)
        answered_at = asked_at + timedelta(seconds=1)
        db.add(
            Message(
                id=uuid4(),
                conversation_id=conversation.id,
                role="user",
                content=qa["question"],
                meta={"demo_seed_version": DEMO_SEED_VERSION},
                created_at=asked_at,
            )
        )
        db.add(
            Message(
                id=uuid4(),
                conversation_id=conversation.id,
                role="assistant",
                content=qa["answer"],
                citations=qa["citations"],
                meta={
                    "demo_seed_version": DEMO_SEED_VERSION,
                    "model": "curated-demo-answer",
                    "insufficient_evidence": False,
                },
                created_at=answered_at,
            )
        )

    conversation.updated_at = start + timedelta(minutes=len(question_answers) * 2)
    await db.flush()
    return True


async def seed_demo_data(
    db: AsyncSession,
    embedder: EmbeddingService | None = None,
) -> dict[str, int | str]:
    """Create demo identities, organization-visible sources and cited chats."""
    # Authentication-only demo startup must not instantiate or download an embedding model.
    # Full indexed fixtures remain available by explicitly enabling DEMO_SEED_CONTENT.
    seed_content = settings.DEMO_SEED_CONTENT
    embedding_service = (embedder or EmbeddingService()) if seed_content else None
    passwords = {
        ADMIN_EMAIL: settings.DEMO_ADMIN_PASSWORD,
        OPERATOR_EMAIL: settings.DEMO_OPERATOR_PASSWORD,
        VIEWER_EMAIL: settings.DEMO_VIEWER_PASSWORD,
    }
    accounts = (
        (ADMIN_EMAIL, "Nexus Demo Administrator", "owner"),
        (OPERATOR_EMAIL, "Nexus Demo Operator", "admin"),
        (VIEWER_EMAIL, "Nexus Demo Viewer", "member"),
    )

    users: dict[str, User] = {}
    users_created = 0
    for email, full_name, _role in accounts:
        user, created = await _ensure_user(
            db,
            email=email,
            full_name=full_name,
            password=passwords[email],
        )
        users[email] = user
        users_created += int(created)

    organization = await _get_or_create_organization(db)
    for email, _full_name, role in accounts:
        await _ensure_membership(
            db,
            organization_id=organization.id,
            user_id=users[email].id,
            role=role,
        )

    documents_created = 0
    conversations_created = 0

    if seed_content:
        # This opt-in path downloads BGE-M3 and creates fully indexed sample data.
        assert embedding_service is not None
        documents, documents_created = await _seed_documents(
            db,
            organization,
            users[ADMIN_EMAIL],
            embedding_service,
        )
        await db.flush()

        answers_with_citations = []
        for qa in DEMO_QUESTIONS:
            document = documents[qa["filename"]]
            citations = await _retrieve_citations(
                db,
                query=qa["question"],
                organization_id=organization.id,
                document=document,
                embedder=embedding_service,
            )
            answers_with_citations.append({**qa, "citations": citations})

        for email, _full_name, _role in accounts:
            created = await _seed_conversation(
                db,
                user=users[email],
                organization=organization,
                question_answers=answers_with_citations,
            )
            conversations_created += int(created)
    else:
        # Keep startup suitable for UI review: create accounts and workspace only.
        # No embedding model, document ingestion, or generated sample conversations.
        await db.flush()

    return {
        "organization_id": str(organization.id),
        "users_created": users_created,
        "documents_created": documents_created,
        "conversations_created": conversations_created,
        "questions_per_demo_user": len(DEMO_QUESTIONS),
    }


async def main() -> None:
    environment = settings.ENVIRONMENT.strip().lower()
    if environment not in {"development", "demo"}:
        raise SystemExit(
            "Demo seeding is disabled for this environment. "
            "Run only against a development/demo database."
        )

    async with async_session_maker() as db:
        try:
            result = await seed_demo_data(db)
            await db.commit()
        except Exception:
            await db.rollback()
            raise

    print("Agentic-RAG demo data is ready.")
    for key, value in result.items():
        print(f"  {key}: {value}")
    print("  Demo organization: Platform Demo Workspace")
    print("  Login accounts: admin@nexus.dev, operator@nexus.dev, viewer@nexus.dev")
    print("  Existing accounts and documents were preserved.")


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
