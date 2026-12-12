"""Contract check proving all 23 catalog operations return ErrorEnvelope (SC-001, SC-002)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.schemas.common import ErrorEnvelope


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
        supabase_url="http://127.0.0.1:54321",  # type: ignore[arg-type]
        supabase_anon_key="anon-key",  # type: ignore[arg-type]
        supabase_service_role_key="service-role-key",  # type: ignore[arg-type]
        database_url="postgresql://postgres:postgres@127.0.0.1:54322/postgres",  # type: ignore[arg-type]
        cors_origins=["http://localhost:3000"],
        git_sha="every-endpoint-test",
    )


BAD_REQUEST_CASES: list[tuple[str, str, dict[str, str], str | None]] = [
    ("get", "/api/v1/health/unknown-sibling", {}, None),
    ("get", "/api/v1/health/ready", {}, None),
    ("get", "/api/v1/me", {}, None),
    ("get", "/api/v1/credentials", {}, None),
    ("put", "/api/v1/credentials/unknown_provider", {"Content-Type": "application/json"}, "{}"),
    ("post", "/api/v1/credentials/unknown_provider/verify", {}, None),
    ("delete", "/api/v1/credentials/unknown_provider", {}, None),
    ("get", "/api/v1/models", {}, None),
    ("get", "/api/v1/brand-kits?limit=0", {}, None),
    ("post", "/api/v1/brand-kits", {"Content-Type": "application/json"}, "{not json"),
    ("get", "/api/v1/brand-kits/not-a-uuid", {}, None),
    ("patch", "/api/v1/brand-kits/not-a-uuid", {"Content-Type": "application/json"}, "{}"),
    ("delete", "/api/v1/brand-kits/not-a-uuid", {}, None),
    ("put", "/api/v1/brand-kits/not-a-uuid/logos/invalid_kind", {}, None),
    ("delete", "/api/v1/brand-kits/not-a-uuid/logos/invalid_kind", {}, None),
    ("post", "/api/v1/generations", {"Content-Type": "application/json"}, "{not json"),
    ("get", "/api/v1/generations/not-a-uuid", {}, None),
    ("post", "/api/v1/generations/not-a-uuid/cancel", {}, None),
    ("get", "/api/v1/content?limit=0", {}, None),
    ("get", "/api/v1/content/not-a-uuid", {}, None),
    ("patch", "/api/v1/content/not-a-uuid", {"Content-Type": "application/json"}, "{}"),
    ("delete", "/api/v1/content/not-a-uuid", {}, None),
    (
        "post",
        "/api/v1/content/not-a-uuid/regenerate",
        {"Content-Type": "application/json"},
        "{not json",
    ),
]


@pytest.mark.parametrize(("method", "url", "headers", "content"), BAD_REQUEST_CASES)
def test_every_endpoint_returns_error_envelope_and_request_id_sc_001_sc_002_api_ac1_api_ac2(
    method: str,
    url: str,
    headers: dict[str, str],
    content: str | None,
) -> None:
    """SC-001, SC-002, API-AC1, API-AC2: Every error uses ErrorEnvelope and X-Request-ID."""
    client = TestClient(create_app(_make_settings()))
    response = client.request(method, url, headers=headers, content=content)

    assert response.status_code >= 400
    envelope = ErrorEnvelope.model_validate(response.json())
    assert str(envelope.error.request_id) == response.headers["X-Request-ID"]
