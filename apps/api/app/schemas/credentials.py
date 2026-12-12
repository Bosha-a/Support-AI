"""Provider credential schemas."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, SecretStr

from app.schemas.common import UtcDateTime


class Provider(StrEnum):
    """Supported BYOK AI providers."""

    GEMINI = "gemini"
    OPENAI = "openai"


class CredentialStatus(BaseModel):
    """Sanitized status of a user's stored provider API key."""

    provider: Provider
    configured: bool
    key_hint: str | None
    status: Literal["unverified", "valid", "invalid"] | None
    last_verified_at: UtcDateTime | None
    last_error_code: str | None


class CredentialsOut(BaseModel):
    """Collection of credential statuses across supported providers."""

    items: list[CredentialStatus]


class CredentialPut(BaseModel):
    """Request payload for saving a provider API key."""

    api_key: SecretStr = Field(min_length=20, max_length=400)
