"""Model catalog endpoints (stub)."""

from __future__ import annotations

from fastapi import APIRouter

from app.errors import NOT_IMPLEMENTED, ApiError
from app.schemas.common import error_responses
from app.schemas.models import ModelsOut

router = APIRouter(prefix="/api/v1/models", tags=["models"])


@router.get("", response_model=ModelsOut, responses=error_responses(401, 501))
def list_models() -> ModelsOut:
    """Return enabled AI models grouped by provider and kind."""
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")
