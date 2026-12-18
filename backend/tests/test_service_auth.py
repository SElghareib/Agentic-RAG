"""Unit tests for machine identity issuance and scope enforcement."""

import json
from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBasicCredentials
from jose import jwt

from app.api import service_auth
from app.core.config import settings


def test_client_credentials_produce_short_lived_audience_bound_token(monkeypatch):
    secret = "nexus-rag-test-client-secret-with-32-characters"
    signing_key = "agentic-rag-test-signing-key-with-at-least-32-characters"
    organization_id = UUID("9a8b7c6d-5e4f-4321-9876-abcdef012345")
    monkeypatch.setattr(
        settings,
        "SERVICE_CLIENTS_JSON",
        json.dumps(
            {
                "nexus-oms": {
                    "secret": secret,
                    "scopes": ["knowledge:search"],
                    "organization_ids": [str(organization_id)],
                }
            }
        ),
    )
    monkeypatch.setattr(settings, "SERVICE_TOKEN_SIGNING_KEY", signing_key)
    monkeypatch.setattr(settings, "SERVICE_TOKEN_TTL_SECONDS", 900)

    result = service_auth.issue_service_token(
        credentials=HTTPBasicCredentials(username="nexus-oms", password=secret),
        grant_type="client_credentials",
        scope="knowledge:search",
    )
    payload = jwt.decode(
        result["access_token"],
        signing_key,
        algorithms=[settings.JWT_ALGORITHM],
        audience=service_auth.SERVICE_AUDIENCE,
        issuer=service_auth.SERVICE_ISSUER,
    )

    assert result["token_type"] == "Bearer"
    assert result["expires_in"] == 900
    assert payload["sub"] == "nexus-oms"
    assert payload["scope"] == ["knowledge:search"]
    assert payload["organization_ids"] == [str(organization_id)]
    assert payload["token_use"] == "service"


@pytest.mark.asyncio
async def test_service_principal_enforces_scope_and_organization_allowlist(monkeypatch):
    secret = "nexus-rag-test-client-secret-with-32-characters"
    signing_key = "agentic-rag-test-signing-key-with-at-least-32-characters"
    organization_id = UUID("9a8b7c6d-5e4f-4321-9876-abcdef012345")
    monkeypatch.setattr(
        settings,
        "SERVICE_CLIENTS_JSON",
        json.dumps(
            {
                "nexus-oms": {
                    "secret": secret,
                    "scopes": ["knowledge:search"],
                    "organization_ids": [str(organization_id)],
                }
            }
        ),
    )
    monkeypatch.setattr(settings, "SERVICE_TOKEN_SIGNING_KEY", signing_key)

    issued = service_auth.issue_service_token(
        credentials=HTTPBasicCredentials(username="nexus-oms", password=secret),
        grant_type="client_credentials",
        scope="knowledge:search",
    )
    principal = await service_auth.get_service_principal(
        HTTPAuthorizationCredentials(
            scheme="Bearer", credentials=issued["access_token"]
        )
    )

    assert principal.client_id == "nexus-oms"
    assert "knowledge:search" in principal.scopes
    assert organization_id in principal.organization_ids
    with pytest.raises(HTTPException) as error:
        await service_auth.require_service_scope("documents:delete")(principal)
    assert error.value.status_code == 403


def test_client_cannot_request_unconfigured_scope(monkeypatch):
    monkeypatch.setattr(
        settings,
        "SERVICE_CLIENTS_JSON",
        json.dumps(
            {
                "nexus-oms": {
                    "secret": "nexus-rag-test-client-secret-with-32-characters",
                    "scopes": ["knowledge:search"],
                    "organization_ids": ["9a8b7c6d-5e4f-4321-9876-abcdef012345"],
                }
            }
        ),
    )
    monkeypatch.setattr(
        settings,
        "SERVICE_TOKEN_SIGNING_KEY",
        "agentic-rag-test-signing-key-with-at-least-32-characters",
    )

    with pytest.raises(HTTPException) as error:
        service_auth.issue_service_token(
            credentials=HTTPBasicCredentials(
                username="nexus-oms",
                password="nexus-rag-test-client-secret-with-32-characters",
            ),
            grant_type="client_credentials",
            scope="knowledge:search approvals:decide",
        )
    assert error.value.status_code == 400
