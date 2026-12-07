"""End-to-end API tests using real PostgreSQL and controlled model boundaries."""

import pytest

from app.core.database import async_session_maker
from app.models.user import OrganizationMember
from app.services.llm.provider import LLMResponse
from app.tasks.ingestion_task import _process_document

from .conftest import create_org, register_user


async def upload_and_process(
    client, org, content="Project Atlas uses PostgreSQL for storage.", filename="notes.txt"
):
    response = await client.post(
        "/api/v1/documents/",
        files={"file": (filename, content.encode(), "text/plain")},
        data={"visibility": "organization"},
        headers=org["headers"],
    )
    assert response.status_code == 201, response.text
    document_id = response.json()["id"]
    document = response.json()
    # The upload route writes a deterministic organization/document path.
    from app.core.config import settings

    path = f"{settings.UPLOAD_DIR}/{org['id']}/{document_id}.txt"
    result = await _process_document(document_id, path, org["id"])
    assert result["status"] == "ready"
    return document


@pytest.mark.asyncio
async def test_upload_ingest_retrieve_and_cite(
    client, upload_dir, deterministic_embeddings, queued_tasks, monkeypatch
):
    from app.services.llm.provider import QwenProvider

    user = await register_user(client)
    org = await create_org(client, user)

    async def fake_generate(self, messages, **kwargs):
        return LLMResponse(
            content="Project Atlas uses PostgreSQL [Source 1].",
            token_usage={"prompt_tokens": 10, "completion_tokens": 8, "total_tokens": 18},
            model="test-model",
            finish_reason="stop",
        )

    monkeypatch.setattr(QwenProvider, "generate_with_retry", fake_generate)
    document = await upload_and_process(client, org)
    assert len(queued_tasks) == 1

    retrieval = await client.post(
        "/api/v1/retrieval/search",
        json={"query": "What database does Project Atlas use?"},
        headers=org["headers"],
    )
    assert retrieval.status_code == 200, retrieval.text
    assert retrieval.json()["results"][0]["chunk"]["document_id"] == document["id"]

    chat = await client.post(
        "/api/v1/chat/",
        json={"query": "What database does Project Atlas use?"},
        headers=org["headers"],
    )
    assert chat.status_code == 200, chat.text
    body = chat.json()
    assert "PostgreSQL" in body["answer"]
    assert body["citations"][0]["document_id"] == document["id"]
    assert body["citations"][0]["filename"] == "notes.txt"


@pytest.mark.asyncio
async def test_cross_organization_access_is_denied(
    client, upload_dir, deterministic_embeddings, queued_tasks
):
    first = await register_user(client, "first")
    second = await register_user(client, "second")
    first_org = await create_org(client, first, "First Org")
    await create_org(client, second, "Second Org")
    await upload_and_process(client, first_org, "Secret roadmap content.")

    response = await client.get(
        "/api/v1/documents/", headers={**second["headers"], "X-Organization-ID": first_org["id"]}
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_private_document_is_hidden_from_another_member(
    client, upload_dir, deterministic_embeddings, queued_tasks
):
    owner = await register_user(client, "owner")
    colleague = await register_user(client, "colleague")
    org = await create_org(client, owner, "Shared Org")

    async with async_session_maker() as session:
        from uuid import UUID

        session.add(
            OrganizationMember(
                organization_id=UUID(org["id"]), user_id=UUID(colleague["id"]), role="member"
            )
        )
        await session.commit()

    upload = await client.post(
        "/api/v1/documents/",
        files={"file": ("private.txt", b"Private salary and contract details.", "text/plain")},
        data={"visibility": "private"},
        headers=org["headers"],
    )
    assert upload.status_code == 201, upload.text
    document_id = upload.json()["id"]
    from app.core.config import settings

    await _process_document(
        document_id, f"{settings.UPLOAD_DIR}/{org['id']}/{document_id}.txt", org["id"]
    )

    colleague_headers = {**colleague["headers"], "X-Organization-ID": org["id"]}
    visible = await client.get("/api/v1/documents/", headers=colleague_headers)
    assert visible.status_code == 200
    assert visible.json()["total"] == 0
    detail = await client.get(f"/api/v1/documents/{document_id}", headers=colleague_headers)
    assert detail.status_code == 404

    owner_search = await client.post(
        "/api/v1/retrieval/search", json={"query": "salary contract"}, headers=org["headers"]
    )
    chunk_id = owner_search.json()["results"][0]["chunk"]["id"]
    assert (
        await client.get(f"/api/v1/retrieval/chunks/{chunk_id}", headers=colleague_headers)
    ).status_code == 404


@pytest.mark.asyncio
async def test_duplicate_upload_returns_existing_document(
    client, upload_dir, deterministic_embeddings, queued_tasks
):
    user = await register_user(client)
    org = await create_org(client, user)
    first = await upload_and_process(client, org, "The same content twice.")
    duplicate = await client.post(
        "/api/v1/documents/",
        files={"file": ("renamed.txt", b"The same content twice.", "text/plain")},
        data={"visibility": "organization"},
        headers=org["headers"],
    )
    assert duplicate.status_code == 201
    assert duplicate.json()["id"] == first["id"]
    assert "already exists" in duplicate.json()["message"]


@pytest.mark.asyncio
async def test_insufficient_evidence_skips_llm(
    client, upload_dir, deterministic_embeddings, queued_tasks, monkeypatch
):
    from app.core.config import settings
    from app.services.llm.provider import QwenProvider

    user = await register_user(client)
    org = await create_org(client, user)
    await upload_and_process(client, org, "Project Atlas uses PostgreSQL.")
    monkeypatch.setattr(settings, "RETRIEVAL_MIN_SIMILARITY", 1.1)

    async def must_not_call(*args, **kwargs):
        raise AssertionError("LLM must not be called without evidence")

    monkeypatch.setattr(QwenProvider, "generate_with_retry", must_not_call)
    response = await client.post(
        "/api/v1/chat/", json={"query": "zzzzunknownnnn"}, headers=org["headers"]
    )
    assert response.status_code == 200, response.text
    assert response.json()["insufficient_evidence"] is True
    assert response.json()["citations"] == []


@pytest.mark.asyncio
async def test_streaming_emits_citation(
    client, upload_dir, deterministic_embeddings, queued_tasks, monkeypatch
):
    from app.services.llm.provider import QwenProvider

    user = await register_user(client)
    org = await create_org(client, user)
    await upload_and_process(client, org, "Project Atlas uses PostgreSQL.")

    async def fake_stream(self, messages, **kwargs):
        yield "Project Atlas uses PostgreSQL "
        yield "[Source 1]."

    monkeypatch.setattr(QwenProvider, "stream_with_retry", fake_stream)
    response = await client.post(
        "/api/v1/chat/stream", json={"query": "What database?"}, headers=org["headers"]
    )
    assert response.status_code == 200
    assert '"type": "citation"' in response.text
    assert '"type": "end"' in response.text
    assert '"insufficient_evidence": false' in response.text


@pytest.mark.asyncio
async def test_mismatched_file_content_is_rejected(
    client, upload_dir, deterministic_embeddings, queued_tasks
):
    user = await register_user(client)
    org = await create_org(client, user)
    response = await client.post(
        "/api/v1/documents/",
        files={"file": ("fake.pdf", b"this is not a pdf", "application/pdf")},
        headers=org["headers"],
    )
    assert response.status_code == 400
    assert "not a valid PDF" in response.json()["detail"]
    assert queued_tasks == []


@pytest.mark.asyncio
async def test_concurrent_duplicate_uploads_create_one_document(
    client, upload_dir, deterministic_embeddings, queued_tasks
):
    import asyncio

    user = await register_user(client)
    org = await create_org(client, user)
    content = b"Concurrent uploads must create only one document record."

    async def upload():
        return await client.post(
            "/api/v1/documents/",
            files={"file": ("same.txt", content, "text/plain")},
            data={"visibility": "organization"},
            headers=org["headers"],
        )

    responses = await asyncio.gather(upload(), upload())
    assert all(response.status_code == 201 for response in responses)
    assert responses[0].json()["id"] == responses[1].json()["id"]
    listing = await client.get("/api/v1/documents/", headers=org["headers"])
    assert listing.json()["total"] == 1
