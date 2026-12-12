"""Health and readiness check schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Liveness health check response."""

    status: Literal["ok"]
    commit: str


class ReadinessOut(BaseModel):
    """Readiness check response."""

    status: Literal["ready"]
    checks: dict[str, Literal["ok"]]
