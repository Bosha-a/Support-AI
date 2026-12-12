"""Unit tests for GET /api/v1/me (AU-AC1, FR-011)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.auth.deps import CurrentUser, get_current_user
from app.config import Settings
from app.main import create_app


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
        supabase_url="http://127.0.0.1:54321",  # type: ignore[arg-type]
        supabase_anon_key="anon-key",  # type: ignore[arg-type]
        supabase_service_role_key="service-role-key",  # type: ignore[arg-type]
        database_url="postgresql://postgres:postgres@127.0.0.1:54322/postgres",  # type: ignore[arg-type]
        cors_origins=["http://localhost:3000"],
        git_sha="me-test",
    )


@pytest.mark.parametrize("email", ["user@example.com", None])
def test_me_returns_current_user_id_and_email_au_ac1(email: str | None) -> None:
    """AU-AC1, FR-011: GET /api/v1/me returns id and nullable email from CurrentUser."""
    uid = uuid4()
    fake_user = CurrentUser(
        id=uid,
        email=email,
        access_token=SecretStr("test-token-value"),
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    app = create_app(_make_settings())
    app.dependency_overrides[get_current_user] = lambda: fake_user

    client = TestClient(app)
    response = client.get("/api/v1/me")

    assert response.status_code == 200
    assert response.json() == {"id": str(uid), "email": email}

    me_responses = app.openapi()["paths"]["/api/v1/me"]["get"]["responses"]
    assert "501" not in me_responses
    assert "401" in me_responses
