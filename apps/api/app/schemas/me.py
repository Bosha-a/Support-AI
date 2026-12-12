"""Current authenticated user schemas."""

from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel


class MeOut(BaseModel):
    """Authenticated user profile returned by GET /api/v1/me."""

    id: UUID
    email: str | None
