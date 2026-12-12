"""Self-test proving the isolation matrix harness flags leaky and undeclared routes (QA-AC1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import APIRouter
from pydantic import AnyHttpUrl, SecretStr

from app.auth.deps import CurrentUser, get_current_user
from app.config import Settings
from app.errors import NOT_IMPLEMENTED, ApiError, install_error_handlers
from app.main import create_app
from app.schemas.common import error_responses
from tests.support.isolation import TestIdentity, run_matrix

pytestmark = pytest.mark.anyio


def _make_settings() -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
        supabase_url=AnyHttpUrl("http://127.0.0.1:54321"),
        supabase_anon_key=SecretStr("anon-key"),
        supabase_service_role_key=SecretStr("service-role-key"),
        database_url=SecretStr("postgresql://postgres:postgres@127.0.0.1:54322/postgres"),
        cors_origins=["http://localhost:3000"],
        git_sha="harness-test",
    )


async def test_isolation_harness_flags_leaky_and_undeclared_501_routes_qa_ac1() -> None:
    """QA-AC1, US2-AC2: Matrix flags 200 leaky route and undeclared 501, passes 404/declared 501."""
    settings = _make_settings()
    app = create_app(settings)
    install_error_handlers(app)

    attacker = TestIdentity(id=uuid4(), token="attacker-token")
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        id=attacker.id,
        email="attacker@example.test",
        access_token=SecretStr(attacker.token),
        expires_at=datetime.now(UTC) + timedelta(hours=1),
    )

    test_router = APIRouter(prefix="/api/v1")

    @test_router.get("/_leaky/{brand_kit_id}")
    def leaky_route(brand_kit_id: UUID) -> dict[str, str]:
        return {"id": str(brand_kit_id)}

    @test_router.get("/_safe/{brand_kit_id}", responses=error_responses(404))
    def safe_route(brand_kit_id: UUID) -> dict[str, str]:
        _ = brand_kit_id
        raise ApiError(404, "item.not_found", "Item not found.")

    @test_router.get("/_stub/{brand_kit_id}", responses=error_responses(404, 501))
    def stub_route(brand_kit_id: UUID) -> dict[str, str]:
        _ = brand_kit_id
        raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")

    @test_router.get("/_undeclared_stub/{brand_kit_id}", responses=error_responses(404))
    def undeclared_stub_route(brand_kit_id: UUID) -> dict[str, str]:
        _ = brand_kit_id
        raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")

    app.include_router(test_router)

    victim_ids = {
        "brand_kit_id": str(uuid4()),
        "generation_id": str(uuid4()),
        "content_id": str(uuid4()),
        "logo_kind": "primary",
    }

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        result = await run_matrix(
            app,
            attacker=attacker,
            victim_ids=victim_ids,
            client=client,
            path_prefix="/api/v1/_",
        )

    assert any("_leaky" in item for item in result.failed)
    assert any("_undeclared_stub" in item for item in result.failed)
    assert any("_safe" in item for item in result.passed)
    assert any("_stub" in item for item in result.not_implemented)
