"""Health check endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

from app.config import Settings

router = APIRouter(prefix="/api/v1", tags=["health"])


class HealthResponse(BaseModel):
    """Liveness health check response."""

    status: Literal["ok"]
    commit: str


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request) -> HealthResponse:
    """Return service liveness status and build commit SHA."""
    settings: Settings = request.app.state.settings
    return HealthResponse(status="ok", commit=settings.git_sha)
