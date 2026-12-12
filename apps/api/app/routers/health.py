"""Health check endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.config import Settings
from app.errors import NOT_IMPLEMENTED, ApiError
from app.schemas.common import error_responses
from app.schemas.health import HealthResponse, ReadinessOut

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request) -> HealthResponse:
    """Return service liveness status and build commit SHA."""
    settings: Settings = request.app.state.settings
    return HealthResponse(status="ok", commit=settings.git_sha)


@router.get(
    "/health/ready",
    response_model=ReadinessOut,
    responses=error_responses(503, 501),
)
def get_health_ready() -> ReadinessOut:
    """Stub readiness probe; database check is implemented with storage."""
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")
