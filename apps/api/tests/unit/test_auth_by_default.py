"""Auth-by-default route enumeration tests (AU-AC3, SC-002, FR-008)."""

from __future__ import annotations

import re
from typing import Any

import httpx
from fastapi.testclient import TestClient

from app.auth.deps import PUBLIC_ROUTES
from app.config import Settings
from app.errors import AUTH_MISSING_TOKEN
from app.main import create_app
from tests.support.tokens import KeyPair, jwks_document, jwks_transport
from tests.unit.test_contract_catalog import CATALOG

_PARAM_VALUES = {
    "brand_kit_id": "00000000-0000-0000-0000-000000000001",
    "generation_id": "00000000-0000-0000-0000-000000000002",
    "content_id": "00000000-0000-0000-0000-000000000003",
    "provider": "gemini",
    "logo_kind": "primary",
}

_VALID_BODIES: dict[tuple[str, str], dict[str, Any]] = {
    ("PUT", "/api/v1/credentials/{provider}"): {
        # Low-entropy placeholder (meets min_length=20) so gitleaks never flags it.
        "json": {"api_key": "x" * 32},
    },
    ("POST", "/api/v1/brand-kits"): {
        "json": {
            "name": "My Brand",
            "colors": [{"hex": "#112233", "role": "primary"}],
            "fonts": {
                "heading": {"family": "Inter", "fallback": "sans-serif"},
                "body": {"family": "Inter", "fallback": "sans-serif"},
            },
        },
    },
    ("PATCH", "/api/v1/brand-kits/{brand_kit_id}"): {
        "json": {"name": "Updated"},
    },
    ("PUT", "/api/v1/brand-kits/{brand_kit_id}/logos/{logo_kind}"): {
        "files": {"file": ("logo.png", b"pngbytes", "image/png")},
    },
    ("POST", "/api/v1/generations"): {
        "json": {
            "brand_kit_id": "00000000-0000-0000-0000-000000000001",
            "platform": "instagram",
            "provider": "gemini",
            "text_model": "gemini-3.5-flash-lite",
            "image_model": None,
            "brief": "Launch announcement for our new product.",
            "goal": "awareness",
            "include_hashtags": True,
            "output": "caption",
        },
    },
    ("PATCH", "/api/v1/content/{content_id}"): {
        "json": {"is_favorite": True},
    },
    ("POST", "/api/v1/content/{content_id}/regenerate"): {
        "json": {
            "scope": "caption",
            "brand_kit_id": "00000000-0000-0000-0000-000000000001",
            "provider": "gemini",
            "text_model": "gemini-3.5-flash-lite",
        },
    },
}


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
        supabase_url="http://127.0.0.1:54321",  # type: ignore[arg-type]
        supabase_anon_key="anon-key",  # type: ignore[arg-type]
        supabase_service_role_key="service-role-key",  # type: ignore[arg-type]
        database_url="postgresql://postgres:postgres@127.0.0.1:54322/postgres",  # type: ignore[arg-type]
        cors_origins=["http://localhost:3000"],
        git_sha="auth-by-default-test",
    )


def _fill_path(path: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        name = match.group(1)
        return _PARAM_VALUES[name]

    return re.sub(r"\{([^}]+)\}", _replace, path)


def test_public_routes_equal_health_and_readiness_only_au_ac3() -> None:
    """AU-AC3: Only GET /api/v1/health and GET /api/v1/health/ready are public."""
    expected_public = frozenset({("GET", "/api/v1/health"), ("GET", "/api/v1/health/ready")})
    assert expected_public == PUBLIC_ROUTES


def test_every_non_public_route_requires_bearer_token_au_ac3_sc_002() -> None:
    """AU-AC3, SC-002, FR-008: Every non-public route returns 401 and declares HTTPBearer."""
    key = KeyPair.generate("ES256")
    http_client = httpx.AsyncClient(transport=jwks_transport(jwks_document(key)))
    app = create_app(_make_settings(), http_client=http_client)

    expected = {(method.upper(), path) for method, path, *_ in CATALOG}
    checked: set[tuple[str, str]] = set()

    with TestClient(app) as client:
        paths = app.openapi()["paths"]

        for path, operations in paths.items():
            for method_lower, op in operations.items():
                method = method_lower.upper()
                checked.add((method, path))
                if (method, path) in PUBLIC_ROUTES:
                    assert "security" not in op
                    continue

                assert "security" in op, f"{method} {path} missing security"
                assert {"HTTPBearer": []} in op["security"]
                assert "401" in op["responses"], f"{method} {path} missing 401 response"

                kwargs = _VALID_BODIES.get((method, path), {})
                response = client.request(method, _fill_path(path), **kwargs)
                assert response.status_code == 401, (
                    f"{method} {path} returned {response.status_code} instead of 401"
                )
                assert response.headers.get("www-authenticate") == "Bearer"
                assert response.json()["error"]["code"] == AUTH_MISSING_TOKEN

    # Every published operation was checked, and the published set is the frozen catalog,
    # so this test can't pass vacuously or skip a route.
    assert checked == expected
