"""Provider key verification seam until feature 006 adapters land."""

from __future__ import annotations

import asyncio
from typing import Protocol

from pydantic import SecretStr

from app.config import Settings
from app.errors import PROVIDER_INVALID_CREDENTIALS, PROVIDER_UNAVAILABLE
from app.schemas.credentials import Provider


class VerificationFailed(Exception):
    """Typed failure raised when a provider rejects or fails key verification."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class Verifier(Protocol):
    """Abstract verification interface satisfied by fake and feature-006 adapters."""

    async def verify(self, provider: Provider, key: SecretStr) -> None:
        """Verify ``key`` against ``provider`` or raise ``VerificationFailed``."""
        ...


class FakeVerifier:
    """Deterministic verifier matching feature 006 FakeAdapter modes."""

    async def verify(self, provider: Provider, key: SecretStr) -> None:
        _ = provider
        raw = key.get_secret_value()
        if raw.startswith("fake-invalid"):
            raise VerificationFailed(PROVIDER_INVALID_CREDENTIALS)
        if raw.startswith("fake-slow"):
            await asyncio.sleep(3.0)


class UnavailableVerifier:
    """Live-mode stand-in until feature 006's adapters exist.

    Raising at construction would make every credentials request (even GET and DELETE)
    fail with 500 when FAKE_PROVIDERS is false, so verification alone reports the provider
    as unreachable: the key is still saved and stays ``unverified``.
    """

    async def verify(self, provider: Provider, key: SecretStr) -> None:
        _ = (provider, key)
        raise VerificationFailed(PROVIDER_UNAVAILABLE)


def get_verifier(settings: Settings) -> Verifier:
    """Return the active key verifier for the configured environment."""
    if settings.fake_providers:
        return FakeVerifier()
    return UnavailableVerifier()


__all__ = [
    "FakeVerifier",
    "UnavailableVerifier",
    "VerificationFailed",
    "Verifier",
    "get_verifier",
]
