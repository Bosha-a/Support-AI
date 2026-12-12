"""Current user endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from app.auth.deps import CurrentUser, get_current_user
from app.schemas.common import error_responses
from app.schemas.me import MeOut

router = APIRouter(prefix="/api/v1", tags=["me"])


@router.get("/me", response_model=MeOut, responses=error_responses(401))
def get_me(user: Annotated[CurrentUser, Depends(get_current_user)]) -> MeOut:
    """Return the authenticated user's profile."""
    return MeOut(id=user.id, email=user.email)
