"""Tests for X-Request-ID propagation middleware (API-R5, API-AC2, FR-005)."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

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
        git_sha="deadbeef",
    )


def _assert_valid_uuid(value: str) -> UUID:
    parsed = UUID(value)
    assert len(value) == 36
    assert str(parsed) == value
    return parsed


def test_canonical_uuid_request_id_is_echoed_api_r5_api_ac2() -> None:
    """API-R5, API-AC2, FR-005: A canonical UUID in X-Request-ID is echoed back."""
    client = TestClient(create_app(_make_settings()))
    rid = str(uuid4())

    response = client.get("/api/v1/health", headers={"X-Request-ID": rid})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == rid


@pytest.mark.parametrize(
    "invalid_id",
    [
        "not-a-uuid",
        "",
        f"{uuid4()}x",  # 37 characters
    ],
)
def test_invalid_request_id_is_replaced_with_new_uuid_api_r5(invalid_id: str) -> None:
    """API-R5, FR-005: Non-UUID, empty, or 37-char X-Request-ID values are replaced."""
    client = TestClient(create_app(_make_settings()))

    response = client.get("/api/v1/health", headers={"X-Request-ID": invalid_id})

    assert response.status_code == 200
    returned = response.headers["X-Request-ID"]
    assert returned != invalid_id
    _assert_valid_uuid(returned)


def test_request_id_present_on_health_unknown_route_and_preflight_api_ac2() -> None:
    """API-AC2, FR-005: X-Request-ID is present on 200, 404, and CORS preflight."""
    client = TestClient(create_app(_make_settings()))

    health_resp = client.get("/api/v1/health")
    assert health_resp.status_code == 200
    _assert_valid_uuid(health_resp.headers["X-Request-ID"])

    not_found_resp = client.get("/api/v1/does-not-exist")
    assert not_found_resp.status_code == 404
    _assert_valid_uuid(not_found_resp.headers["X-Request-ID"])

    preflight_resp = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preflight_resp.status_code == 200
    _assert_valid_uuid(preflight_resp.headers["X-Request-ID"])
