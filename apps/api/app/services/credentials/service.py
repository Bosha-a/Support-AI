"""Business logic for storing, verifying, and checking user provider API keys."""

from __future__ import annotations

import asyncio
import logging
from typing import Protocol
from uuid import UUID

from pydantic import SecretStr

from app.config import Settings
from app.errors import (
    CREDENTIALS_INVALID,
    CREDENTIALS_MESSAGES,
    CREDENTIALS_MISSING,
    CREDENTIALS_NOT_FOUND,
    PROVIDER_BAD_RESPONSE,
    PROVIDER_INVALID_CREDENTIALS,
    PROVIDER_QUOTA_EXCEEDED,
    PROVIDER_RATE_LIMITED,
    PROVIDER_TIMEOUT,
    PROVIDER_UNAVAILABLE,
    PROVIDER_VERIFY_UNREACHABLE_RECHECK_MESSAGE,
    PROVIDER_VERIFY_UNREACHABLE_SAVE_MESSAGE,
    ApiError,
)
from app.logging import register_secret
from app.schemas.credentials import CredentialStatus, Provider
from app.services.credentials.formats import check_format, key_hint
from app.services.credentials.store import CredentialState, CredentialStore
from app.services.credentials.verifier import VerificationFailed, Verifier, get_verifier

logger = logging.getLogger(__name__)

_TRANSIENT_PROVIDER_CODES = frozenset(
    {
        PROVIDER_TIMEOUT,
        PROVIDER_UNAVAILABLE,
        PROVIDER_RATE_LIMITED,
        PROVIDER_BAD_RESPONSE,
    }
)


class CredentialStoreProtocol(Protocol):
    """Persistence contract satisfied by ``CredentialStore`` and unit fakes."""

    async def save(
        self,
        user_id: UUID,
        provider: Provider,
        key: SecretStr,
        key_hint: str,
    ) -> UUID: ...

    async def read(self, user_id: UUID, provider: Provider) -> SecretStr | None: ...

    async def delete(self, user_id: UUID, provider: Provider) -> bool: ...

    async def set_status(
        self,
        user_id: UUID,
        provider: Provider,
        status: CredentialState,
        error_code: str | None,
        verified: bool,
    ) -> None: ...

    async def list(self, user_id: UUID) -> list[CredentialStatus]: ...


def _unconfigured_status(provider: Provider) -> CredentialStatus:
    return CredentialStatus(
        provider=provider,
        configured=False,
        key_hint=None,
        status=None,
        last_verified_at=None,
        last_error_code=None,
    )


class CredentialsService:
    """User-scoped orchestrator for Vault key storage and provider verification."""

    def __init__(
        self,
        settings: Settings,
        *,
        store: CredentialStoreProtocol | None = None,
        verifier: Verifier | None = None,
    ) -> None:
        self._settings = settings
        self._store: CredentialStoreProtocol = (
            store if store is not None else CredentialStore(settings)
        )
        self._verifier: Verifier = verifier if verifier is not None else get_verifier(settings)

    async def list_status(self, user_id: UUID) -> list[CredentialStatus]:
        """Return status for every supported provider in enum order."""
        configured = {row.provider: row for row in await self._store.list(user_id)}
        return [configured.get(provider) or _unconfigured_status(provider) for provider in Provider]

    async def save(
        self,
        user_id: UUID,
        provider: Provider,
        key: SecretStr,
    ) -> CredentialStatus:
        """Register secret, validate format, store in Vault, and verify with provider."""
        register_secret(key.get_secret_value())
        trimmed = check_format(provider, key, allow_fake=self._settings.fake_providers)
        register_secret(trimmed.get_secret_value())

        hint = key_hint(trimmed)
        await self._store.save(user_id, provider, trimmed, hint)
        return await self._verify_and_record(user_id, provider, trimmed, on_save=True)

    async def verify(self, user_id: UUID, provider: Provider) -> CredentialStatus:
        """Re-verify an already stored provider key and return its updated status."""
        key = await self._store.read(user_id, provider)
        if key is None:
            raise ApiError(
                status=409,
                code=CREDENTIALS_MISSING,
                message=CREDENTIALS_MESSAGES[CREDENTIALS_MISSING],
            )
        register_secret(key.get_secret_value())
        return await self._verify_and_record(user_id, provider, key, on_save=False)

    async def remove(self, user_id: UUID, provider: Provider) -> None:
        """Delete a stored provider key and its Vault secret, or raise 404 if absent."""
        deleted = await self._store.delete(user_id, provider)
        if not deleted:
            raise ApiError(
                status=404,
                code=CREDENTIALS_NOT_FOUND,
                message=CREDENTIALS_MESSAGES[CREDENTIALS_NOT_FOUND],
            )

    async def get_key_for_job(self, user_id: UUID, provider: Provider) -> SecretStr:
        """Retrieve a usable provider key for background/generation jobs."""
        row = next(
            (item for item in await self._store.list(user_id) if item.provider == provider),
            None,
        )
        if row is None:
            raise ApiError(
                status=409,
                code=CREDENTIALS_MISSING,
                message=CREDENTIALS_MESSAGES[CREDENTIALS_MISSING],
            )
        if row.status == "invalid":
            raise ApiError(
                status=409,
                code=CREDENTIALS_INVALID,
                message=CREDENTIALS_MESSAGES[CREDENTIALS_INVALID],
            )
        key = await self._store.read(user_id, provider)
        if key is None:
            raise ApiError(
                status=409,
                code=CREDENTIALS_MISSING,
                message=CREDENTIALS_MESSAGES[CREDENTIALS_MISSING],
            )
        register_secret(key.get_secret_value())
        return key

    async def mark_invalid(self, user_id: UUID, provider: Provider) -> None:
        """Mark a stored key invalid after a provider authentication rejection in a job."""
        await self._store.set_status(
            user_id,
            provider,
            "invalid",
            PROVIDER_INVALID_CREDENTIALS,
            False,
        )

    async def _verify_and_record(
        self,
        user_id: UUID,
        provider: Provider,
        key: SecretStr,
        *,
        on_save: bool,
    ) -> CredentialStatus:
        unreachable_msg = (
            PROVIDER_VERIFY_UNREACHABLE_SAVE_MESSAGE
            if on_save
            else PROVIDER_VERIFY_UNREACHABLE_RECHECK_MESSAGE
        )
        unreachable_details: dict[str, object] = {"key_saved": True} if on_save else {}

        try:
            async with asyncio.timeout(self._settings.verify_timeout_s):
                await self._verifier.verify(provider, key)
        except TimeoutError as exc:
            logger.warning(
                "credential_verification_failed provider=%s code=%s",
                provider.value,
                PROVIDER_TIMEOUT,
            )
            raise ApiError(
                status=502,
                code=PROVIDER_TIMEOUT,
                message=unreachable_msg,
                details=unreachable_details,
            ) from exc
        except VerificationFailed as exc:
            logger.warning(
                "credential_verification_failed provider=%s code=%s",
                provider.value,
                exc.code,
            )
            if exc.code == PROVIDER_INVALID_CREDENTIALS:
                await self._store.set_status(
                    user_id,
                    provider,
                    "invalid",
                    PROVIDER_INVALID_CREDENTIALS,
                    True,
                )
                return await self._require_status(user_id, provider)
            if exc.code == PROVIDER_QUOTA_EXCEEDED:
                await self._store.set_status(
                    user_id,
                    provider,
                    "valid",
                    PROVIDER_QUOTA_EXCEEDED,
                    True,
                )
                return await self._require_status(user_id, provider)

            mapped_code = (
                exc.code if exc.code in _TRANSIENT_PROVIDER_CODES else PROVIDER_BAD_RESPONSE
            )
            raise ApiError(
                status=502,
                code=mapped_code,
                message=unreachable_msg,
                details=unreachable_details,
            ) from exc

        await self._store.set_status(user_id, provider, "valid", None, True)
        return await self._require_status(user_id, provider)

    async def _require_status(self, user_id: UUID, provider: Provider) -> CredentialStatus:
        for item in await self._store.list(user_id):
            if item.provider == provider:
                return item
        return _unconfigured_status(provider)
