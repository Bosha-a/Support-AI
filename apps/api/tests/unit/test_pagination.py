"""Tests for cursor pagination codec and OpenAPI bounds (US4-AC1, API-R10, FR-010)."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.auth.deps import CurrentUser, get_current_user
from app.config import Settings
from app.main import create_app
from app.schemas.common import decode_cursor, encode_cursor


def _authed_client() -> TestClient:
    app = create_app(_make_settings())
    fake_user = CurrentUser(
        id=uuid4(),
        email="tester@example.com",
        access_token=SecretStr("test-token-value"),
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )
    app.dependency_overrides[get_current_user] = lambda: fake_user
    return TestClient(app)


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
        supabase_url="http://127.0.0.1:54321",  # type: ignore[arg-type]
        supabase_anon_key="anon-key",  # type: ignore[arg-type]
        supabase_service_role_key="service-role-key",  # type: ignore[arg-type]
        database_url="postgresql://postgres:postgres@127.0.0.1:54322/postgres",  # type: ignore[arg-type]
        cors_origins=["http://localhost:3000"],
        git_sha="pagination-test",
    )


def _b64_json(payload: object) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def test_cursor_round_trip_including_equal_timestamps_us4_ac1_api_r10() -> None:
    """US4-AC1, API-R10: encode_cursor/decode_cursor preserve (created_at, id) even on ties."""
    ts = datetime(2026, 12, 12, 10, 0, 0, tzinfo=UTC)
    id_a = uuid4()
    id_b = uuid4()

    cursor_a = encode_cursor(ts, id_a)
    cursor_b = encode_cursor(ts, id_b)

    assert cursor_a != cursor_b
    assert "=" not in cursor_a
    assert decode_cursor(cursor_a) == (ts, id_a)
    assert decode_cursor(cursor_b) == (ts, id_b)


@pytest.mark.parametrize("bad_limit", [0, 51])
def test_limit_out_of_range_returns_422_naming_limit_fr_010(bad_limit: int) -> None:
    """FR-010, API-R10: limit outside 1..50 returns 422 validation.failed naming limit."""
    client = _authed_client()
    response = client.get(f"/api/v1/brand-kits?limit={bad_limit}")

    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation.failed"
    assert "limit" in body["details"]["fields"]


@pytest.mark.parametrize(
    "bad_cursor",
    [
        "bad",
        _b64_json({"x": 1}),
        _b64_json({"c": "2026-12-12T10:00:00Z", "i": "not-a-uuid"}),
    ],
)
def test_invalid_cursor_returns_400_before_stub_api_r10(bad_cursor: str) -> None:
    """API-R10: Malformed cursor returns 400 pagination.invalid_cursor before reaching 501 stub."""
    client = _authed_client()
    response = client.get("/api/v1/brand-kits", params={"cursor": bad_cursor})

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "pagination.invalid_cursor"


def test_openapi_limit_parameter_bounds_and_default_us4_ac1() -> None:
    """US4-AC1, FR-010: OpenAPI limit query parameter has default 20, min 1, max 50."""
    doc = create_app(_make_settings()).openapi()
    params = doc["paths"]["/api/v1/brand-kits"]["get"]["parameters"]
    limit_param = next(p for p in params if p["name"] == "limit" and p["in"] == "query")
    schema = limit_param["schema"]
    assert schema["default"] == 20
    assert schema["minimum"] == 1
    assert schema["maximum"] == 50


def test_oversized_cursor_is_rejected_before_decoding_fr_010() -> None:
    """FR-010: a cursor longer than 512 characters is a validation error naming `cursor`."""
    client = _authed_client()
    response = client.get("/api/v1/brand-kits", params={"cursor": "A" * 513})

    assert response.status_code == 422
    assert "cursor" in response.json()["error"]["details"]["fields"]
