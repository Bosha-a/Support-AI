"""FastAPI authentication dependencies and public-route allowlist (AU-R8, AU-R9)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import SecretStr

from app.auth.jwt import JwksCache, verify_access_token
from app.config import Settings
from app.errors import AUTH_INVALID_TOKEN, AUTH_MESSAGES, AUTH_MISSING_TOKEN, ApiError
from app.logging import register_secret

PUBLIC_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", "/api/v1/health"),
        ("GET", "/api/v1/health/ready"),
    }
)

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CurrentUser:
    """Verified caller identity extracted strictly from validated JWT claims."""

    id: UUID
    email: str | None
    access_token: SecretStr
    expires_at: datetime


async def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> CurrentUser:
    """Authenticate the incoming request using its Authorization: Bearer token."""
    if credentials is None:
        raw_auth = request.headers.get("authorization")
        if raw_auth is None or not raw_auth.strip():
            raise ApiError(
                status=401,
                code=AUTH_MISSING_TOKEN,
                message=AUTH_MESSAGES[AUTH_MISSING_TOKEN],
                headers={"WWW-Authenticate": "Bearer"},
            )
        parts = raw_auth.strip().split(None, 1)
        if parts[0].lower() != "bearer":
            raise ApiError(
                status=401,
                code=AUTH_INVALID_TOKEN,
                message=AUTH_MESSAGES[AUTH_INVALID_TOKEN],
                headers={"WWW-Authenticate": "Bearer"},
            )
        raise ApiError(
            status=401,
            code=AUTH_MISSING_TOKEN,
            message=AUTH_MESSAGES[AUTH_MISSING_TOKEN],
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials.strip()
    if not token:
        raise ApiError(
            status=401,
            code=AUTH_MISSING_TOKEN,
            message=AUTH_MESSAGES[AUTH_MISSING_TOKEN],
            headers={"WWW-Authenticate": "Bearer"},
        )

    register_secret(token)
    settings: Settings = request.app.state.settings
    jwks: JwksCache = request.app.state.jwks
    claims = await verify_access_token(token, settings, jwks)
    return CurrentUser(
        id=claims.sub,
        email=claims.email,
        access_token=SecretStr(token),
        expires_at=claims.exp,
    )
