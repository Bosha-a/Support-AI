"""Supabase JWT verification and async JWKS caching (AU-R6, AU-R7, AU-R8)."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

import httpx
import jwt
from jwt import PyJWK
from pydantic import AfterValidator, BaseModel, Field, ValidationError, field_validator

from app.config import Settings
from app.errors import (
    AUTH_INVALID_TOKEN,
    AUTH_MESSAGES,
    AUTH_TOKEN_EXPIRED,
    ApiError,
)

logger = logging.getLogger(__name__)

_ALLOWED_JWKS_ALGS = frozenset({"ES256", "RS256"})


def _to_utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


UtcClaimDateTime = Annotated[datetime, AfterValidator(_to_utc_datetime)]


def _auth_error(code: str) -> ApiError:
    return ApiError(
        status=401,
        code=code,
        message=AUTH_MESSAGES[code],
        headers={"WWW-Authenticate": "Bearer"},
    )


class TokenClaims(BaseModel):
    """Verified Supabase access-token claims (data-model.md TokenClaims)."""

    sub: UUID
    email: str | None = None
    aud: str | list[str]
    iss: str
    exp: UtcClaimDateTime
    role: Literal["authenticated"]
    is_anonymous: bool = Field(default=False)

    @field_validator("aud", mode="after")
    @classmethod
    def _validate_aud(cls, value: str | list[str]) -> str | list[str]:
        if isinstance(value, str):
            if value != "authenticated":
                raise ValueError("aud must contain authenticated")
        elif "authenticated" not in value:
            raise ValueError("aud must contain authenticated")
        return value

    @field_validator("is_anonymous", mode="after")
    @classmethod
    def _reject_anonymous(cls, value: bool) -> bool:
        if value:
            raise ValueError("anonymous sessions are not allowed")
        return value


class JwksCache:
    """Async JWKS key cache: 10-minute TTL, single-flight lock, 30 s cooldown.

    Failure handling:
    - After a failed fetch, no further fetch is attempted until a retry deadline
      (``forced_cooldown_seconds`` later); callers keep using cached keys meanwhile.
    - Cached keys are trusted for at most ``max_stale_seconds`` after the last
      successful fetch. Past that, the cache fails closed (every token is refused),
      so a key Supabase has retired can't stay trusted indefinitely while the
      JWKS endpoint is unreachable.
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        url: str,
        *,
        ttl_seconds: float = 600.0,
        forced_cooldown_seconds: float = 30.0,
        max_stale_seconds: float = 3600.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._client = client
        self._url = url
        self._ttl_seconds = ttl_seconds
        self._forced_cooldown_seconds = forced_cooldown_seconds
        self._max_stale_seconds = max_stale_seconds
        self._clock = clock
        self._keys: dict[str, tuple[PyJWK, str | None]] = {}
        # Time of the last *successful* fetch only; failures never touch it.
        self._fetched_at: float | None = None
        self._last_forced_refresh: float | None = None
        self._retry_after: float | None = None
        self._lock = asyncio.Lock()

    def _is_stale(self) -> bool:
        if self._fetched_at is None:
            return True
        return (self._clock() - self._fetched_at) >= self._ttl_seconds

    def _enforce_max_stale(self) -> None:
        if (
            self._keys
            and self._fetched_at is not None
            and (self._clock() - self._fetched_at) >= self._max_stale_seconds
        ):
            logger.error("JWKS keys exceeded the maximum stale age; refusing all tokens")
            self._keys = {}

    async def _refresh(self, *, force: bool) -> None:
        async with self._lock:
            now = self._clock()
            if self._retry_after is not None and now < self._retry_after:
                return
            if not force:
                if self._keys and not self._is_stale():
                    return
            elif (
                self._last_forced_refresh is not None
                and (now - self._last_forced_refresh) < self._forced_cooldown_seconds
            ):
                return

            if force:
                self._last_forced_refresh = now

            try:
                response = await self._client.get(self._url)
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
                raw_keys = payload.get("keys")
                if not isinstance(raw_keys, list):
                    raise ValueError("JWKS response missing keys list")

                parsed_keys: dict[str, tuple[PyJWK, str | None]] = {}
                for entry in raw_keys:
                    if not isinstance(entry, dict):
                        continue
                    kid = entry.get("kid")
                    if not isinstance(kid, str) or not kid:
                        continue
                    jwk_obj = PyJWK.from_dict(entry)
                    alg = entry.get("alg")
                    parsed_keys[kid] = (jwk_obj, alg if isinstance(alg, str) else None)

                self._keys = parsed_keys
                self._fetched_at = self._clock()
                self._retry_after = None
            except Exception as exc:
                self._retry_after = self._clock() + self._forced_cooldown_seconds
                logger.warning("JWKS refresh failed (%s); keeping cached keys", type(exc).__name__)

    async def key_for(self, kid: str) -> tuple[PyJWK, str | None] | None:
        """Return (PyJWK, alg) for kid, refreshing on stale cache or unknown kid."""
        if not self._keys or self._is_stale():
            await self._refresh(force=False)
        self._enforce_max_stale()
        if kid in self._keys:
            return self._keys[kid]

        await self._refresh(force=True)
        self._enforce_max_stale()
        return self._keys.get(kid)


async def verify_access_token(
    token: str,
    settings: Settings,
    jwks: JwksCache,
) -> TokenClaims:
    """Verify a Supabase bearer JWT and return validated TokenClaims."""
    try:
        header = jwt.get_unverified_header(token)
    except jwt.PyJWTError as exc:
        raise _auth_error(AUTH_INVALID_TOKEN) from exc

    alg = header.get("alg")
    if not isinstance(alg, str):
        raise _auth_error(AUTH_INVALID_TOKEN)

    expected_issuer = f"{str(settings.supabase_url).rstrip('/')}/auth/v1"

    signing_key: Any
    allowed_algs: list[str]
    if settings.jwt_mode == "hs256":
        if alg != "HS256" or settings.supabase_jwt_secret is None:
            raise _auth_error(AUTH_INVALID_TOKEN)
        signing_key = settings.supabase_jwt_secret.get_secret_value()
        allowed_algs = ["HS256"]
    else:
        if alg not in _ALLOWED_JWKS_ALGS:
            raise _auth_error(AUTH_INVALID_TOKEN)
        kid = header.get("kid")
        if not isinstance(kid, str) or not kid:
            raise _auth_error(AUTH_INVALID_TOKEN)
        key_entry = await jwks.key_for(kid)
        if key_entry is None:
            logger.error("JWT references unknown JWKS key id")
            raise _auth_error(AUTH_INVALID_TOKEN)
        jwk_obj, key_alg = key_entry
        if key_alg is not None and key_alg != alg:
            raise _auth_error(AUTH_INVALID_TOKEN)
        signing_key = jwk_obj.key
        allowed_algs = [alg]

    try:
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=allowed_algs,
            audience="authenticated",
            issuer=expected_issuer,
            leeway=0,
            options={
                "require": ["exp", "sub", "aud", "iss", "role"],
                "verify_aud": True,
                "verify_iss": True,
                "verify_exp": True,
                # iat is informational, not a validity claim (RFC 7519 4.1.6). Checking
                # it with leeway 0 rejects fresh tokens whenever the auth server's clock
                # runs even a second ahead of ours. Expiry stays exact.
                "verify_iat": False,
            },
        )
    except jwt.ExpiredSignatureError as exc:
        raise _auth_error(AUTH_TOKEN_EXPIRED) from exc
    except jwt.PyJWTError as exc:
        raise _auth_error(AUTH_INVALID_TOKEN) from exc

    try:
        return TokenClaims.model_validate(payload)
    except ValidationError as exc:
        raise _auth_error(AUTH_INVALID_TOKEN) from exc
