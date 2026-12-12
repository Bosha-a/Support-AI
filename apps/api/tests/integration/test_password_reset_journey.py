"""Integration tests for password recovery link and password update (US2-AC1, US2-AC2)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import httpx
import pytest

from app.config import Settings
from tests.integration.conftest import MailpitHelper, TestUser

pytestmark = pytest.mark.anyio


async def test_password_reset_journey_and_enumeration_resistance_us2_ac1_us2_ac2(
    integration_settings: Settings,
    create_user: Callable[..., Awaitable[TestUser]],
    mailpit: MailpitHelper,
) -> None:
    """US2-AC1, US2-AC2: Recovery email updates password and unknown emails return same status."""
    base_url = str(integration_settings.supabase_url).rstrip("/")
    anon_key = integration_settings.supabase_anon_key.get_secret_value()
    old_password = "OldPassword123!"
    new_password = "NewPassword456!"
    user = await create_user(password=old_password, confirmed=True)

    async with httpx.AsyncClient(
        base_url=base_url,
        headers={"apikey": anon_key},
        timeout=10.0,
    ) as auth_client:
        # 1 & 6. Known and unknown email recovery requests return the same HTTP status.
        known_resp = await auth_client.post("/auth/v1/recover", json={"email": user.email})
        unknown_resp = await auth_client.post(
            "/auth/v1/recover",
            json={"email": f"missing-{uuid4().hex[:8]}@example.test"},
        )
        assert known_resp.status_code == unknown_resp.status_code
        known_resp.raise_for_status()

        # 2. Mailpit receives recovery link for /auth/confirm?type=recovery&next=/reset-password.
        confirm_url = await mailpit.find_confirm_url(user.email)
        query = parse_qs(urlparse(confirm_url).query)
        assert query.get("type") == ["recovery"]
        assert query.get("next") == ["/reset-password"]
        token_hash = query["token_hash"][0]

        # 3. Verify recovery token_hash -> returns session with access_token.
        verify_resp = await auth_client.post(
            "/auth/v1/verify",
            json={"type": "recovery", "token_hash": token_hash},
        )
        verify_resp.raise_for_status()
        recovery_token = verify_resp.json()["access_token"]

        # 4. Short password is refused; valid 8+ char password succeeds.
        short_update = await auth_client.put(
            "/auth/v1/user",
            headers={"Authorization": f"Bearer {recovery_token}"},
            json={"password": "short77"},
        )
        assert short_update.status_code in {400, 422}

        ok_update = await auth_client.put(
            "/auth/v1/user",
            headers={"Authorization": f"Bearer {recovery_token}"},
            json={"password": new_password},
        )
        ok_update.raise_for_status()

        # 5. New password signs in; old password is refused.
        new_login = await auth_client.post(
            "/auth/v1/token?grant_type=password",
            json={"email": user.email, "password": new_password},
        )
        new_login.raise_for_status()

        old_login = await auth_client.post(
            "/auth/v1/token?grant_type=password",
            json={"email": user.email, "password": old_password},
        )
        assert old_login.status_code == 400
