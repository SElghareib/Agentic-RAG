"""Real PostgreSQL fixtures for API and tenant-isolation tests."""

from collections.abc import AsyncIterator
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text

from app.core.config import settings
from app.core.database import engine
from app.main import app


@pytest_asyncio.fixture
async def db_clean() -> AsyncIterator[None]:
    """Truncate application tables while preserving the migrated schema."""
    async with engine.begin() as connection:
        await connection.execute(
            text(
                "TRUNCATE users, organizations, organization_members, documents, "
                "chunks, conversations, messages, evaluation_runs, request_traces "
                "RESTART IDENTITY CASCADE"
            )
        )
    yield
    # asyncpg connections are loop-bound; never pool them across function-scoped
    # pytest event loops.
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_clean: None) -> AsyncIterator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
        yield http


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    return settings.UPLOAD_DIR


@pytest.fixture
def deterministic_embeddings(monkeypatch):
    """Small deterministic vectors keep integration tests independent of model downloads."""
    import math

    from app.services.ingestion.embedder import EmbeddingService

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

    monkeypatch.setattr(EmbeddingService, "embed_batch", embed_batch)
    monkeypatch.setattr(EmbeddingService, "embed_query", embed_query)
    # Test vectors verify plumbing, not semantic quality. Evidence-threshold
    # behavior is tested explicitly with an impossible threshold.
    monkeypatch.setattr(settings, "RETRIEVAL_MIN_SIMILARITY", -1.0)


@pytest.fixture
def queued_tasks(monkeypatch):
    """Capture Celery enqueue calls; tests execute the worker pipeline explicitly."""
    from app.api.routes import documents

    queued: list[tuple[str, str, str]] = []
    monkeypatch.setattr(
        documents.process_document_task,
        "delay",
        lambda *args: queued.append(args),
    )
    return queued


async def register_user(client: httpx.AsyncClient, name: str | None = None) -> dict:
    email = f"{name or uuid4().hex}@example.com"
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "test-password", "full_name": name or "Test User"},
    )
    assert response.status_code == 201, response.text
    login = await client.post(
        "/api/v1/auth/login", data={"username": email, "password": "test-password"}
    )
    assert login.status_code == 200, login.text
    return {
        "id": response.json()["id"],
        "email": email,
        "headers": {"Authorization": f"Bearer {login.json()['access_token']}"},
    }


async def create_org(client: httpx.AsyncClient, user: dict, name: str | None = None) -> dict:
    response = await client.post(
        "/api/v1/auth/organizations",
        json={"name": name or f"Org {uuid4().hex[:8]}"},
        headers=user["headers"],
    )
    assert response.status_code == 201, response.text
    return {
        "id": response.json()["id"],
        "headers": {**user["headers"], "X-Organization-ID": response.json()["id"]},
    }
