import pytest
from sqlalchemy import select

from app.core.config import settings
from app.core.database import async_session_maker
from app.core.security import verify_password
from app.models import Chunk, Conversation, Document, Message, OrganizationMember, User
from scripts.seed_demo import (
    ADMIN_EMAIL,
    DEMO_QUESTIONS,
    OPERATOR_EMAIL,
    VIEWER_EMAIL,
    seed_demo_data,
)


@pytest.mark.asyncio
async def test_demo_seed_creates_grounded_content_for_all_demo_accounts(
    db_clean, deterministic_embeddings, monkeypatch
):
    # Full indexed fixtures are opt-in in normal environments so lightweight
    # startup does not download the embedding model. This test exercises that
    # explicit path with deterministic embeddings and no model/network access.
    monkeypatch.setattr(settings, "DEMO_SEED_CONTENT", True)

    async with async_session_maker() as db:
        first = await seed_demo_data(db)
        await db.commit()
        second = await seed_demo_data(db)
        await db.commit()

        assert first["users_created"] == 3
        assert first["documents_created"] == 4
        assert first["conversations_created"] == 3
        assert second["users_created"] == 0
        assert second["documents_created"] == 0
        assert second["conversations_created"] == 0

        users = list((await db.execute(select(User))).scalars().all())
        assert {user.email for user in users} == {
            ADMIN_EMAIL,
            OPERATOR_EMAIL,
            VIEWER_EMAIL,
        }
        seeded_passwords = {
            ADMIN_EMAIL: "NexusAdmin123!",
            OPERATOR_EMAIL: "NexusOperator123!",
            VIEWER_EMAIL: "NexusViewer123!",
        }
        assert all(
            verify_password(seeded_passwords[user.email], user.hashed_password) for user in users
        )

        documents = list((await db.execute(select(Document))).scalars().all())
        assert len(documents) == 4
        assert all(document.status == "ready" for document in documents)
        assert all(document.visibility == "organization" for document in documents)

        chunks = list((await db.execute(select(Chunk))).scalars().all())
        assert chunks
        assert all(chunk.embedding is not None for chunk in chunks)

        conversations = list((await db.execute(select(Conversation))).scalars().all())
        assert len(conversations) == 3
        for conversation in conversations:
            messages = list(
                (
                    await db.execute(
                        select(Message)
                        .where(Message.conversation_id == conversation.id)
                        .order_by(Message.created_at)
                    )
                )
                .scalars()
                .all()
            )
            assert len(messages) == len(DEMO_QUESTIONS) * 2
            assert [message.role for message in messages] == [
                role for _ in DEMO_QUESTIONS for role in ("user", "assistant")
            ]
            assistant_messages = messages[1::2]
            assert all(message.citations for message in assistant_messages)
            assert all(
                message.meta.get("insufficient_evidence") is False for message in assistant_messages
            )

        memberships = list((await db.execute(select(OrganizationMember))).scalars().all())
        assert len(memberships) == 3
