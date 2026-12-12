"""Current user endpoints (stub)."""

from __future__ import annotations

from fastapi import APIRouter

from app.errors import NOT_IMPLEMENTED, ApiError
from app.schemas.common import error_responses
from app.schemas.me import MeOut

router = APIRouter(prefix="/api/v1", tags=["me"])


@router.get("/me", response_model=MeOut, responses=error_responses(401, 501))
def get_me() -> MeOut:
    """Return the authenticated user's profile."""
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")
