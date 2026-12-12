"""Unit tests for JWT claim verification, JWKS caching, and log redaction (AU-AC2, AU-AC4)."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
import pytest
from pydantic import AnyHttpUrl, SecretStr

from app.auth.jwt import JwksCache, TokenClaims, verify_access_token
from app.config import Settings
from app.errors import AUTH_INVALID_TOKEN, AUTH_TOKEN_EXPIRED, ApiError
from app.logging import install_redaction, register_secret
from tests.support.tokens import DEFAULT_ISSUER, KeyPair, jwks_document, jwks_transport, make_token

JWKS_URL = f"{DEFAULT_ISSUER}/.well-known/jwks.json"

pytestmark = pytest.mark.anyio


def _make_settings(*, jwt_mode: str = "jwks", jwt_secret: str | None = None) -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
        supabase_url=AnyHttpUrl("http://127.0.0.1:54321"),
        supabase_anon_key=SecretStr("anon-key"),
        supabase_service_role_key=SecretStr("service-role-key"),
        database_url=SecretStr("postgresql://postgres:postgres@127.0.0.1:54322/postgres"),
        cors_origins=["http://localhost:3000"],
        jwt_mode=jwt_mode,  # type: ignore[arg-type]
        supabase_jwt_secret=SecretStr(jwt_secret) if jwt_secret else None,
        git_sha="jwt-test",
    )


def _tamper_payload(token: str) -> str:
    header, payload, sig = token.split(".")
    flipped = ("A" if payload[0] != "A" else "B") + payload[1:]
    return f"{header}.{flipped}.{sig}"


@pytest.mark.parametrize("alg", ["ES256", "RS256"])
async def test_valid_asymmetric_tokens_return_claims(alg: str) -> None:
    """AU-AC2: Valid ES256 and RS256 tokens verify against JWKS and return TokenClaims."""
    key = KeyPair.generate(alg=alg)  # type: ignore[arg-type]
    transport = jwks_transport(jwks_document(key))
    async with httpx.AsyncClient(transport=transport) as client:
        cache = JwksCache(client, JWKS_URL)
        token = make_token(key)
        claims = await verify_access_token(token, _make_settings(), cache)

    assert isinstance(claims, TokenClaims)
    assert isinstance(claims.sub, UUID)
    assert claims.role == "authenticated"
    assert claims.is_anonymous is False


async def test_future_iat_from_auth_clock_skew_is_accepted_au_ac2() -> None:
    """AU-AC2: iat is not a validity claim. A token issued a few seconds "in the future"
    by an auth server whose clock runs ahead (Docker, hosted Supabase) must still verify;
    expiry stays exact (leeway 0 on exp)."""
    key = KeyPair.generate("ES256")
    future = int((datetime.now(UTC) + timedelta(seconds=5)).timestamp())
    async with httpx.AsyncClient(transport=jwks_transport(jwks_document(key))) as client:
        cache = JwksCache(client, JWKS_URL)
        claims = await verify_access_token(make_token(key, iat=future), _make_settings(), cache)

    assert claims.role == "authenticated"


async def test_expired_token_returns_token_expired_au_ac2(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """AU-AC2, AU-AC4: Valid signature with past exp raises 401 auth.token_expired."""
    install_redaction()
    key = KeyPair.generate("ES256")
    past = int((datetime.now(UTC) - timedelta(seconds=10)).timestamp())
    token = make_token(key, exp=past)
    register_secret(token)

    async with httpx.AsyncClient(transport=jwks_transport(jwks_document(key))) as client:
        cache = JwksCache(client, JWKS_URL)
        with caplog.at_level(logging.DEBUG), pytest.raises(ApiError) as exc_info:
            await verify_access_token(token, _make_settings(), cache)

    assert exc_info.value.status == 401
    assert exc_info.value.code == AUTH_TOKEN_EXPIRED
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}
    assert token not in caplog.text
    assert token.split(".")[1] not in caplog.text


async def test_expired_token_with_bad_signature_returns_invalid_token_au_ac2() -> None:
    """AU-AC2: Signature is verified before exp so tampered expired tokens get invalid_token."""
    key_a = KeyPair.generate("ES256", kid="k1")
    key_b = KeyPair.generate("ES256", kid="k1")
    past = int((datetime.now(UTC) - timedelta(seconds=10)).timestamp())
    token = make_token(key_b, exp=past)

    async with httpx.AsyncClient(transport=jwks_transport(jwks_document(key_a))) as client:
        cache = JwksCache(client, JWKS_URL)
        with pytest.raises(ApiError) as exc_info:
            await verify_access_token(token, _make_settings(), cache)

    assert exc_info.value.code == AUTH_INVALID_TOKEN


@pytest.mark.parametrize(
    "case_name",
    [
        "tampered_payload",
        "wrong_aud",
        "wrong_iss",
        "unknown_key",
        "alg_none",
        "hs256_public_key_confusion",
        "missing_sub",
        "non_uuid_sub",
        "role_anon",
        "is_anonymous_true",
    ],
)
async def test_invalid_tokens_raise_auth_invalid_token_without_logging_secret(
    case_name: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """AU-AC2, AU-AC4: All invalid token classes fail closed with auth.invalid_token."""
    install_redaction()
    key = KeyPair.generate("ES256", kid="trusted-kid")
    other_key = KeyPair.generate("ES256", kid="untrusted-kid")

    if case_name == "tampered_payload":
        token = _tamper_payload(make_token(key))
    elif case_name == "wrong_aud":
        token = make_token(key, aud="other")
    elif case_name == "wrong_iss":
        token = make_token(key, iss="https://other-project.supabase.co/auth/v1")
    elif case_name == "unknown_key":
        token = make_token(other_key)
    elif case_name == "alg_none":
        token = make_token(key, alg="none")
    elif case_name == "hs256_public_key_confusion":
        token = make_token(key, alg="HS256", signing_key=key.public_key_pem())
    elif case_name == "missing_sub":
        token = make_token(key, omit=("sub",))
    elif case_name == "non_uuid_sub":
        token = make_token(key, sub="not-a-uuid")
    elif case_name == "role_anon":
        token = make_token(key, role="anon")
    elif case_name == "is_anonymous_true":
        token = make_token(key, is_anonymous=True)
    else:
        raise AssertionError(case_name)

    register_secret(token)
    async with httpx.AsyncClient(transport=jwks_transport(jwks_document(key))) as client:
        cache = JwksCache(client, JWKS_URL)
        with caplog.at_level(logging.DEBUG), pytest.raises(ApiError) as exc_info:
            await verify_access_token(token, _make_settings(), cache)

    assert exc_info.value.status == 401
    assert exc_info.value.code == AUTH_INVALID_TOKEN
    assert exc_info.value.headers == {"WWW-Authenticate": "Bearer"}
    assert token not in caplog.text
    assert token.split(".")[1] not in caplog.text


async def test_unknown_kid_triggers_one_refresh_and_accepts_rotated_key() -> None:
    """AU-R6: Key rotation fetches JWKS once on unknown kid and accepts the new key."""
    old_key = KeyPair.generate("ES256", kid="old-kid")
    new_key = KeyPair.generate("ES256", kid="new-kid")
    serve_new = False

    def handler(_request: httpx.Request) -> httpx.Response:
        doc = jwks_document(old_key, new_key) if serve_new else jwks_document(old_key)
        return httpx.Response(200, json=doc)

    transport = jwks_transport(handler)
    async with httpx.AsyncClient(transport=transport) as client:
        cache = JwksCache(client, JWKS_URL)
        await verify_access_token(make_token(old_key), _make_settings(), cache)
        assert transport.call_count == 1

        serve_new = True
        claims = await verify_access_token(make_token(new_key), _make_settings(), cache)
        assert isinstance(claims.sub, UUID)
        assert transport.call_count == 2


async def test_concurrent_unknown_kid_tokens_force_at_most_one_refresh_per_30s() -> None:
    """AU-R6: 50 concurrent unknown-kid tokens perform at most one forced JWKS refresh."""
    trusted = KeyPair.generate("ES256", kid="trusted")
    transport = jwks_transport(jwks_document(trusted))

    async with httpx.AsyncClient(transport=transport) as client:
        cache = JwksCache(client, JWKS_URL)
        await verify_access_token(make_token(trusted), _make_settings(), cache)
        assert transport.call_count == 1

        unknown_tokens = [
            make_token(KeyPair.generate("ES256", kid=f"rogue-{i}")) for i in range(50)
        ]
        results = await asyncio.gather(
            *(verify_access_token(tok, _make_settings(), cache) for tok in unknown_tokens),
            return_exceptions=True,
        )

    assert all(isinstance(r, ApiError) and r.code == AUTH_INVALID_TOKEN for r in results)
    assert transport.call_count == 2


class _FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _flaky_jwks(key: KeyPair) -> tuple[Any, dict[str, bool]]:
    state = {"fail": False}

    def handler(_request: httpx.Request) -> httpx.Response:
        if state["fail"]:
            return httpx.Response(503, json={"error": "down"})
        return httpx.Response(200, json=jwks_document(key))

    return jwks_transport(handler), state


async def test_refresh_failure_keeps_serving_cached_keys() -> None:
    """AU-R6: Failed JWKS refresh preserves previously cached keys."""
    key = KeyPair.generate("ES256", kid="k1")
    transport, state = _flaky_jwks(key)
    clock = _FakeClock()
    async with httpx.AsyncClient(transport=transport) as client:
        cache = JwksCache(client, JWKS_URL, clock=clock)
        await verify_access_token(make_token(key), _make_settings(), cache)
        state["fail"] = True
        clock.now += 601  # past the 10-minute TTL
        claims = await verify_access_token(make_token(key), _make_settings(), cache)

    assert isinstance(claims.sub, UUID)


async def test_failed_refresh_sets_a_retry_deadline_au_r6() -> None:
    """AU-R6: After a failed fetch, callers reuse cached keys without refetching until
    the retry deadline passes; the successful-fetch time is not touched."""
    key = KeyPair.generate("ES256", kid="k1")
    transport, state = _flaky_jwks(key)
    clock = _FakeClock()
    async with httpx.AsyncClient(transport=transport) as client:
        cache = JwksCache(client, JWKS_URL, clock=clock)
        await verify_access_token(make_token(key), _make_settings(), cache)
        fetched_at = cache._fetched_at
        state["fail"] = True
        clock.now += 601
        for _ in range(20):
            await verify_access_token(make_token(key), _make_settings(), cache)
        assert transport.call_count == 2  # one success, one failed refresh
        assert cache._fetched_at == fetched_at

        clock.now += 31  # retry deadline passed
        await verify_access_token(make_token(key), _make_settings(), cache)
        assert transport.call_count == 3


async def test_keys_older_than_max_stale_age_fail_closed_au_r6() -> None:
    """AU-R6: While the JWKS endpoint stays down, cached keys stop being trusted once
    the last successful fetch is older than max_stale_seconds."""
    key = KeyPair.generate("ES256", kid="k1")
    transport, state = _flaky_jwks(key)
    clock = _FakeClock()
    async with httpx.AsyncClient(transport=transport) as client:
        cache = JwksCache(client, JWKS_URL, clock=clock, max_stale_seconds=3600)
        await verify_access_token(make_token(key), _make_settings(), cache)
        state["fail"] = True

        clock.now += 3599
        await verify_access_token(make_token(key), _make_settings(), cache)

        clock.now += 2
        with pytest.raises(ApiError) as exc_info:
            await verify_access_token(make_token(key), _make_settings(), cache)
        assert exc_info.value.code == AUTH_INVALID_TOKEN

        state["fail"] = False
        clock.now += 31  # after the retry deadline, a successful fetch restores trust
        claims = await verify_access_token(make_token(key), _make_settings(), cache)
        assert isinstance(claims.sub, UUID)


async def test_hs256_mode_accepts_hs256_and_refuses_es256() -> None:
    """AU-R7: JWT_MODE=hs256 accepts HS256 signed with SUPABASE_JWT_SECRET and rejects ES256."""
    secret = "super-secret-hs256-signing-key-32bytes"
    settings = _make_settings(jwt_mode="hs256", jwt_secret=secret)
    es_key = KeyPair.generate("ES256")
    hs_token = make_token(alg="HS256", signing_key=secret)
    es_token = make_token(es_key)

    async with httpx.AsyncClient(transport=jwks_transport(jwks_document(es_key))) as client:
        cache = JwksCache(client, JWKS_URL)
        claims = await verify_access_token(hs_token, settings, cache)
        assert isinstance(claims.sub, UUID)

        with pytest.raises(ApiError) as exc_info:
            await verify_access_token(es_token, settings, cache)
        assert exc_info.value.code == AUTH_INVALID_TOKEN


async def test_cached_verification_under_5ms_and_zero_jwks_fetches() -> None:
    """Performance: Cached token verification averages <5 ms over 100 runs with no JWKS fetch."""
    key = KeyPair.generate("ES256")
    transport = jwks_transport(jwks_document(key))
    settings = _make_settings()
    token = make_token(key)

    async with httpx.AsyncClient(transport=transport) as client:
        cache = JwksCache(client, JWKS_URL)
        await verify_access_token(token, settings, cache)
        assert transport.call_count == 1

        start = time.perf_counter()
        for _ in range(100):
            await verify_access_token(token, settings, cache)
        elapsed_ms = (time.perf_counter() - start) * 1000.0

    assert transport.call_count == 1
    assert (elapsed_ms / 100.0) < 5.0
