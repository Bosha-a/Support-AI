"""Contract convention checks across every OpenAPI component schema (FR-004, API-R4)."""

from __future__ import annotations

import re
from typing import Any

from app.config import Settings
from app.main import create_app

SNAKE_CASE_RE = re.compile(r"^[a-z][a-z0-9_]*$")
# ModelOut.id is a provider model slug (e.g. "gemini-3.5-flash-lite"), not a UUID.
NON_UUID_ID_EXCEPTIONS = {("ModelOut", "id")}


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
        supabase_url="http://127.0.0.1:54321",  # type: ignore[arg-type]
        supabase_anon_key="anon-key",  # type: ignore[arg-type]
        supabase_service_role_key="service-role-key",  # type: ignore[arg-type]
        database_url="postgresql://postgres:postgres@127.0.0.1:54322/postgres",  # type: ignore[arg-type]
        cors_origins=["http://localhost:3000"],
        git_sha="convention-test",
    )


def _has_format(prop_schema: dict[str, Any], expected_format: str) -> bool:
    if prop_schema.get("format") == expected_format:
        return True
    any_of = prop_schema.get("anyOf", [])
    return any(
        isinstance(branch, dict) and branch.get("format") == expected_format for branch in any_of
    )


def test_component_schemas_follow_wire_conventions_fr_004_api_r4() -> None:
    """FR-004, API-R4: snake_case fields, UUID id/*_id, date-time *_at, no ValidationError."""
    doc = create_app(_make_settings()).openapi()
    schemas: dict[str, Any] = doc["components"]["schemas"]

    assert "HTTPValidationError" not in schemas
    assert "ValidationError" not in schemas

    for schema_name, schema_def in schemas.items():
        properties: dict[str, Any] = schema_def.get("properties", {})
        for prop_name, prop_schema in properties.items():
            assert SNAKE_CASE_RE.match(prop_name), f"{schema_name}.{prop_name} is not snake_case"
            if (prop_name == "id" or prop_name.endswith("_id")) and (
                schema_name,
                prop_name,
            ) not in NON_UUID_ID_EXCEPTIONS:
                assert _has_format(prop_schema, "uuid"), (
                    f"{schema_name}.{prop_name} must have format: uuid"
                )
            if prop_name.endswith("_at"):
                assert _has_format(prop_schema, "date-time"), (
                    f"{schema_name}.{prop_name} must have format: date-time"
                )
