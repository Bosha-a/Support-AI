"""Integration tests for email sign-up, confirmation via Mailpit, and sign-in (US1-AC1-AC4)."""

from __future__ import annotations

from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import httpx
import pytest

from app.config import Settings
from tests.integration.conftest import MailpitHelper

pytestmark = pytest.mark.anyio


async def test_signup_confirmation_and_signin_journey_us1_ac1_us1_ac4(
    integration_settings: Settings,
    supabase_admin: httpx.AsyncClient,
    api: httpx.AsyncClient,
    mailpit: MailpitHelper,
) -> None:
    """US1-AC1, US1-AC4: Sign-up requires confirmation, Mailpit link confirms, short pw rejected."""
    base_url = str(integration_settings.supabase_url).rstrip("/")
    anon_key = integration_settings.supabase_anon_key.get_secret_value()
    email = f"signup-{uuid4().hex[:10]}@example.test"
    password = "StrongPassword123!"
    created_user_id: str | None = None

    async with httpx.AsyncClient(
        base_url=base_url,
        headers={"apikey": anon_key},
        timeout=10.0,
    ) as auth_client:
        try:
            # 6. Short password is refused and creates no user.
            short_email = f"short-{uuid4().hex[:10]}@example.test"
            short_resp = await auth_client.post(
                "/auth/v1/signup",
                json={"email": short_email, "password": "short77"},
            )
            assert short_resp.status_code in {400, 422}
            users_check = await supabase_admin.get("/auth/v1/admin/users")
            users_check.raise_for_status()
            assert all(u.get("email") != short_email for u in users_check.json().get("users", []))

            # 1. Valid sign-up creates unconfirmed user and dispatches confirmation email.
            signup_resp = await auth_client.post(
                "/auth/v1/signup",
                json={"email": email, "password": password},
            )
            signup_resp.raise_for_status()
            signup_data = signup_resp.json()
            created_user_id = signup_data["id"]

            # 2. Password grant before confirmation is refused.
            unconfirmed_login = await auth_client.post(
                "/auth/v1/token?grant_type=password",
                json={"email": email, "password": password},
            )
            assert unconfirmed_login.status_code == 400
            assert unconfirmed_login.json().get("error_code") == "email_not_confirmed"

            # 3. Mailpit receives confirmation link with token_hash & type=email.
            confirm_url = await mailpit.find_confirm_url(email)
            query = parse_qs(urlparse(confirm_url).query)
            assert query.get("type") == ["email"]
            token_hash = query["token_hash"][0]

            # 4. Verify token_hash against Auth.
            verify_resp = await auth_client.post(
                "/auth/v1/verify",
                json={"type": "email", "token_hash": token_hash},
            )
            verify_resp.raise_for_status()

            # 5. Password grant now succeeds with sub matching user id.
            confirmed_login = await auth_client.post(
                "/auth/v1/token?grant_type=password",
                json={"email": email, "password": password},
            )
            confirmed_login.raise_for_status()
            login_data = confirmed_login.json()
            assert login_data["user"]["id"] == created_user_id
            access_token = login_data["access_token"]
            refresh_token = login_data["refresh_token"]
            assert access_token

            # 6. Call GET /api/v1/me through the API app with the real token (US1 + US3).
            me_resp = await api.get(
                "/api/v1/me",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            assert me_resp.status_code == 200
            assert me_resp.json() == {"id": created_user_id, "email": email}

            # 7. Sign out revokes the refresh token so it cannot be reused.
            logout_resp = await auth_client.post(
                "/auth/v1/logout",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            assert logout_resp.status_code in {200, 204}

            refresh_resp = await auth_client.post(
                "/auth/v1/token?grant_type=refresh_token",
                json={"refresh_token": refresh_token},
            )
            assert refresh_resp.status_code in {400, 401}
        finally:
            if created_user_id is not None:
                await supabase_admin.delete(f"/auth/v1/admin/users/{created_user_id}")
