"""Integration tests for JWT verification against real local Supabase tokens (AU-AC1-AC4)."""

from __future__ import annotations

import logging

import httpx
import pytest

from app.errors import AUTH_INVALID_TOKEN, AUTH_MISSING_TOKEN
from tests.integration.conftest import TestUser
from tests.support.tokens import KeyPair, make_token

pytestmark = pytest.mark.anyio


def _flip_signature_char(token: str) -> str:
    header, payload, sig = token.split(".")
    flipped_last = "A" if sig[-1] != "A" else "B"
    return f"{header}.{payload}.{sig[:-1]}{flipped_last}"


async def test_real_token_and_auth_failures_against_me_au_ac1_au_ac4(
    api: httpx.AsyncClient,
    user_a: TestUser,
    user_b: TestUser,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """AU-AC1, AU-AC2, AU-AC4, FR-007: Real token succeeds; bad tokens fail without logging."""
    with caplog.at_level(logging.DEBUG):
        ok = await api.get(
            "/api/v1/me",
            headers={"Authorization": f"Bearer {user_a.token}"},
        )
        assert ok.status_code == 200
        assert ok.json() == {"id": str(user_a.id), "email": user_a.email}

        tampered_token = _flip_signature_char(user_a.token)
        tampered = await api.get(
            "/api/v1/me",
            headers={"Authorization": f"Bearer {tampered_token}"},
        )
        assert tampered.status_code == 401
        assert tampered.json()["error"]["code"] == AUTH_INVALID_TOKEN

        foreign_token = make_token(KeyPair.generate("ES256"), sub=str(user_a.id))
        foreign = await api.get(
            "/api/v1/me",
            headers={"Authorization": f"Bearer {foreign_token}"},
        )
        assert foreign.status_code == 401
        assert foreign.json()["error"]["code"] == AUTH_INVALID_TOKEN

        missing = await api.get("/api/v1/me")
        assert missing.status_code == 401
        assert missing.json()["error"]["code"] == AUTH_MISSING_TOKEN

        # Client-supplied user ID in query or header must never override verified sub.
        spoofed = await api.get(
            f"/api/v1/me?user_id={user_b.id}",
            headers={
                "Authorization": f"Bearer {user_a.token}",
                "X-User-Id": str(user_b.id),
            },
        )
        assert spoofed.status_code == 200
        assert spoofed.json()["id"] == str(user_a.id)

    for tok in (user_a.token, tampered_token, foreign_token):
        assert tok not in caplog.text
        assert tok.split(".")[1] not in caplog.text
