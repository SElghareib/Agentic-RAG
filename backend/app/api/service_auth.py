"""Scoped service credentials; these are intentionally distinct from user JWTs."""

import json
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from fastapi import Depends, Form, HTTPException, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBasic,
    HTTPBasicCredentials,
    HTTPBearer,
)
from jose import JWTError, jwt

from app.core.config import settings

SERVICE_ISSUER = "agentic-rag"
SERVICE_AUDIENCE = "agentic-rag-api"
SERVICE_TOKEN_ALGORITHM = "HS256"

basic_auth = HTTPBasic(auto_error=False)
bearer_auth = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class ServicePrincipal:
    client_id: str
    scopes: frozenset[str]
    organization_ids: frozenset[UUID]


def _signing_key() -> str:
    key = settings.SERVICE_TOKEN_SIGNING_KEY
    is_placeholder = key.lower().startswith(("replace-with-", "change-me", "your-"))
    if len(key) < 32 or is_placeholder:
        raise HTTPException(
            status_code=503,
            detail="Service token signing key is not configured",
        )
    return key


def _load_service_clients() -> dict[str, dict[str, Any]]:
    """Load machine identities from deployment configuration.

    The request may choose a configured client, but cannot define its own permissions.
    """
    try:
        clients = json.loads(settings.SERVICE_CLIENTS_JSON.strip() or "{}")
    except (TypeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Service authentication is misconfigured",
        ) from exc

    if not isinstance(clients, dict):
        raise HTTPException(
            status_code=503,
            detail="Service authentication is misconfigured",
        )
    return clients


def issue_service_token(
    credentials: HTTPBasicCredentials | None = Depends(basic_auth),
    grant_type: str = Form(...),
    scope: str = Form(default=""),
) -> dict[str, Any]:
    """Exchange provisioned credentials for a short-lived token.

    Scope and organization claims are copied only from the server-side client registry.
    """
    if grant_type != "client_credentials":
        raise HTTPException(
            status_code=400,
            detail="grant_type must be client_credentials",
        )
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Client authentication required",
            headers={"WWW-Authenticate": "Basic"},
        )

    client = _load_service_clients().get(credentials.username)
    configured_secret = client.get("secret", "") if isinstance(client, dict) else ""
    if (
        not isinstance(configured_secret, str)
        or len(configured_secret) < 32
        or configured_secret.lower().startswith(("replace-with-", "change-me", "your-"))
        or not secrets.compare_digest(credentials.password, configured_secret)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid client credentials",
            headers={"WWW-Authenticate": "Basic"},
        )

    raw_scopes = client.get("scopes", [])
    if not isinstance(raw_scopes, list) or not all(
        isinstance(value, str) and value.strip() for value in raw_scopes
    ):
        raise HTTPException(
            status_code=503,
            detail="Service scope configuration is invalid",
        )

    configured_scopes = set(raw_scopes)
    requested_scopes = set(scope.split()) if scope.strip() else configured_scopes
    if not requested_scopes or not requested_scopes.issubset(configured_scopes):
        raise HTTPException(
            status_code=400,
            detail="Requested scope is not allowed",
        )

    raw_organization_ids = client.get("organization_ids", [])
    if not isinstance(raw_organization_ids, list):
        raise HTTPException(
            status_code=503,
            detail="Service organization allowlist is invalid",
        )

    try:
        organization_ids = {UUID(str(value)) for value in raw_organization_ids}
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Service organization allowlist is invalid",
        ) from exc

    if not organization_ids:
        raise HTTPException(
            status_code=503,
            detail="Service organization allowlist is empty",
        )

    # Keep this signing key and algorithm separate from human-session JWT settings.
    now = datetime.now(UTC)
    expires_in = settings.SERVICE_TOKEN_TTL_SECONDS
    payload = {
        "iss": SERVICE_ISSUER,
        "aud": SERVICE_AUDIENCE,
        "sub": credentials.username,
        "token_use": "service",
        "scope": sorted(requested_scopes),
        "organization_ids": sorted(str(value) for value in organization_ids),
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    token = jwt.encode(
        payload,
        _signing_key(),
        algorithm=SERVICE_TOKEN_ALGORITHM,
    )
    return {
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": expires_in,
        "scope": " ".join(sorted(requested_scopes)),
    }


async def get_service_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_auth),
) -> ServicePrincipal:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Service bearer token required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        payload = jwt.decode(
            credentials.credentials,
            _signing_key(),
            algorithms=[SERVICE_TOKEN_ALGORITHM],
            issuer=SERVICE_ISSUER,
            audience=SERVICE_AUDIENCE,
        )
        raw_organization_ids = payload.get("organization_ids", [])
        raw_scopes = payload.get("scope", [])
        if (
            not isinstance(raw_organization_ids, list)
            or not isinstance(raw_scopes, list)
        ):
            raise ValueError("Invalid service token claims")
        if not all(isinstance(value, str) for value in raw_scopes):
            raise ValueError("Invalid service token scopes")

        organization_ids = frozenset(UUID(value) for value in raw_organization_ids)
    except (JWTError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired service token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("token_use") != "service" or not isinstance(payload.get("sub"), str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid service token",
        )

    return ServicePrincipal(
        client_id=payload["sub"],
        scopes=frozenset(raw_scopes),
        organization_ids=organization_ids,
    )


def require_service_scope(required_scope: str):
    async def dependency(
        principal: ServicePrincipal = Depends(get_service_principal),
    ) -> ServicePrincipal:
        if required_scope not in principal.scopes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Service token lacks the required scope",
            )
        return principal

    return dependency
