"""Tests for narrowed CORS policy (US4-AC2, API-AC4, FR-012)."""

from __future__ import annotations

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
        cors_origins=["https://app.example"],
        git_sha="cors-test",
    )


def test_disallowed_origin_gets_no_cors_grant_us4_ac2_api_ac4() -> None:
    """US4-AC2, API-AC4, FR-012: Unlisted origin preflight gets no Allow-Origin."""
    client = TestClient(create_app(_make_settings()))
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert "access-control-allow-origin" not in response.headers


def test_allowed_origin_preflight_and_exposed_headers_fr_012() -> None:
    """FR-012: Allowed origin disallows credentials and allows/exposes expected headers."""
    client = TestClient(create_app(_make_settings()))

    preflight = client.options(
        "/api/v1/generations",
        headers={
            "Origin": "https://app.example",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": (
                "Authorization, Content-Type, Idempotency-Key, X-Request-ID"
            ),
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "https://app.example"
    assert "access-control-allow-credentials" not in preflight.headers

    allow_headers = {
        h.strip().lower()
        for h in preflight.headers.get("access-control-allow-headers", "").split(",")
        if h.strip()
    }
    assert {"idempotency-key", "x-request-id"}.issubset(allow_headers)

    simple = client.get("/api/v1/health", headers={"Origin": "https://app.example"})
    assert simple.status_code == 200
    expose_headers = {
        h.strip().lower()
        for h in simple.headers.get("access-control-expose-headers", "").split(",")
        if h.strip()
    }
    assert {"x-request-id", "retry-after"}.issubset(expose_headers)


def test_unhandled_error_keeps_cors_grant_for_allowed_origin_fr_012_api_r9() -> None:
    """FR-012, API-R9: a 500 from an allowed origin stays readable (CORS grant + request ID)."""
    app = create_app(_make_settings())

    @app.get("/api/v1/_test_boom")
    def boom() -> None:
        raise RuntimeError("secret sk-abc123")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/api/v1/_test_boom", headers={"Origin": "https://app.example"})

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == "https://app.example"
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]
    assert "sk-abc123" not in response.text
