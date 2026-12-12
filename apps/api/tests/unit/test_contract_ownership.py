"""Ownership contract tests enforcing 404 (never 403) (API-AC3, FR-008, SC-003)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from fastapi.testclient import TestClient

from app.config import Settings
from app.errors import not_found
from app.main import create_app

RESOURCE_PARAMS = (
    "{brand_kit_id}",
    "{generation_id}",
    "{content_id}",
    "{provider}",
    "{logo_kind}",
)


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
        supabase_url="http://127.0.0.1:54321",  # type: ignore[arg-type]
        supabase_anon_key="anon-key",  # type: ignore[arg-type]
        supabase_service_role_key="service-role-key",  # type: ignore[arg-type]
        database_url="postgresql://postgres:postgres@127.0.0.1:54322/postgres",  # type: ignore[arg-type]
        cors_origins=["http://localhost:3000"],
        git_sha="ownership-test",
    )


def test_no_operation_declares_403_and_resource_paths_declare_404_fr_008_sc_003() -> None:
    """FR-008, SC-003: OpenAPI never declares 403 and always declares 404 on resource paths."""
    paths: dict[str, Any] = create_app(_make_settings()).openapi()["paths"]
    for path, methods in paths.items():
        for method, operation in methods.items():
            responses = operation.get("responses", {})
            assert "403" not in responses, f"{method.upper()} {path} must not declare 403"
            if any(param in path for param in RESOURCE_PARAMS):
                assert "404" in responses, f"{method.upper()} {path} must declare 404"


def test_not_found_helper_returns_uniform_404_api_ac3_fr_008() -> None:
    """API-AC3, FR-008: not_found('brand_kit') returns 404 without leaking existence."""
    app = create_app(_make_settings())
    test_router = APIRouter(prefix="/api/v1/_test")

    @test_router.get("/missing-kit")
    def missing_kit() -> None:
        raise not_found("brand_kit")

    app.include_router(test_router)
    client = TestClient(app)

    response = client.get("/api/v1/_test/missing-kit")
    assert response.status_code == 404
    body = response.json()["error"]
    assert body["code"] == "brand_kit.not_found"
    assert "exist" not in body["message"].lower()
    assert "own" not in body["message"].lower()
    assert "forbidden" not in body["message"].lower()
    assert body["message"] == "Brand Kit not found."
