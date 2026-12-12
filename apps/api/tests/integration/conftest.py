"""Pytest fixtures for Auth and API integration tests against local Supabase."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from uuid import UUID, uuid4

import httpx
import pytest
from httpx import ASGITransport

from app.config import Settings
from app.main import create_app

API_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = API_DIR / ".env"
MAILPIT_BASE_URL = "http://127.0.0.1:54324"
_CONFIRM_LINK_RE = re.compile(r"(/auth/confirm\?[^\s\"'<>]+)")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Mark every test under tests/integration/ with pytest.mark.integration."""
    for item in items:
        if "integration" in Path(item.fspath).parts:
            item.add_marker(pytest.mark.integration)


@dataclass
class TestUser:
    """Confirmed local Supabase user provisioned by integration fixtures."""

    __test__ = False

    id: UUID
    email: str
    password: str
    token: str
    refresh_token: str = ""


def _load_integration_settings() -> Settings:
    if not ENV_FILE.exists():
        pytest.fail("Start the local stack: pnpm dev:start")
    try:
        return Settings(_env_file=ENV_FILE, fake_providers=True)  # type: ignore[call-arg]
    except Exception as exc:
        pytest.fail(f"Start the local stack: pnpm dev:start ({exc})")


def _ensure_supabase_reachable(supabase_url: str) -> None:
    try:
        resp = httpx.get(f"{supabase_url}/auth/v1/health", timeout=2.0)
        if resp.status_code >= 500:
            pytest.fail("Start the local stack: pnpm dev:start")
    except httpx.HTTPError:
        pytest.fail("Start the local stack: pnpm dev:start")


@pytest.fixture(scope="session")
def integration_settings() -> Settings:
    """Load Settings from apps/api/.env and confirm local Supabase Auth is reachable."""
    settings = _load_integration_settings()
    _ensure_supabase_reachable(str(settings.supabase_url).rstrip("/"))
    return settings


@pytest.fixture
async def supabase_admin(integration_settings: Settings) -> AsyncIterator[httpx.AsyncClient]:
    """Test-only async HTTP client authenticated with the local service-role key."""
    base_url = str(integration_settings.supabase_url).rstrip("/")
    service_key = integration_settings.supabase_service_role_key.get_secret_value()
    async with httpx.AsyncClient(
        base_url=base_url,
        headers={
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
        },
        timeout=10.0,
    ) as client:
        yield client


@pytest.fixture
async def create_user(
    supabase_admin: httpx.AsyncClient,
    integration_settings: Settings,
) -> AsyncIterator[Callable[..., Awaitable[TestUser]]]:
    """Factory fixture creating local Supabase users and deleting them on teardown."""
    created_ids: list[str] = []
    anon_key = integration_settings.supabase_anon_key.get_secret_value()

    async def _create(
        email: str | None = None,
        password: str = "TestPassword123!",
        confirmed: bool = True,
    ) -> TestUser:
        resolved_email = email or f"test-{uuid4().hex[:10]}@example.test"
        resp = await supabase_admin.post(
            "/auth/v1/admin/users",
            json={
                "email": resolved_email,
                "password": password,
                "email_confirm": confirmed,
            },
        )
        resp.raise_for_status()
        user_data: dict[str, Any] = resp.json()
        user_id = str(user_data["id"])
        created_ids.append(user_id)

        token = ""
        refresh_token = ""
        if confirmed:
            tok_resp = await supabase_admin.post(
                "/auth/v1/token?grant_type=password",
                headers={"apikey": anon_key},
                json={"email": resolved_email, "password": password},
            )
            tok_resp.raise_for_status()
            tok_data = tok_resp.json()
            token = tok_data["access_token"]
            refresh_token = tok_data.get("refresh_token", "")

        return TestUser(
            id=UUID(user_id),
            email=resolved_email,
            password=password,
            token=token,
            refresh_token=refresh_token,
        )

    yield _create

    for user_id in reversed(created_ids):
        await supabase_admin.delete(f"/auth/v1/admin/users/{user_id}")


@pytest.fixture
async def user_a(create_user: Callable[..., Awaitable[TestUser]]) -> TestUser:
    """First confirmed test user."""
    return await create_user()


@pytest.fixture
async def user_b(create_user: Callable[..., Awaitable[TestUser]]) -> TestUser:
    """Second confirmed test user."""
    return await create_user()


@pytest.fixture
async def api(integration_settings: Settings) -> AsyncIterator[httpx.AsyncClient]:
    """AsyncClient bound to the FastAPI app with lifespan active (JWKS cache ready)."""
    app = create_app(integration_settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://test",
        ) as client,
    ):
        yield client


class MailpitHelper:
    """Helper to fetch the latest confirmation or recovery URL from local Mailpit."""

    async def find_confirm_url(self, email: str) -> str:
        async with httpx.AsyncClient(base_url=MAILPIT_BASE_URL, timeout=10.0) as client:
            search = await client.get("/api/v1/search", params={"query": f"to:{email}"})
            search.raise_for_status()
            messages = search.json().get("messages", [])
            assert messages, f"No Mailpit message found for {email}"
            msg_id = messages[0]["ID"]
            msg_resp = await client.get(f"/api/v1/message/{msg_id}")
            msg_resp.raise_for_status()
            body = msg_resp.json()
            text = (body.get("HTML") or "") + "\n" + (body.get("Text") or "")
            match = _CONFIRM_LINK_RE.search(text)
            assert match, f"No /auth/confirm link found in Mailpit message for {email}"
            parsed = urlparse(match.group(1))
            return f"{parsed.path}?{parsed.query}" if parsed.query else parsed.path


@pytest.fixture
def mailpit() -> MailpitHelper:
    """Mailpit HTTP API helper for local email verification tests."""
    return MailpitHelper()
