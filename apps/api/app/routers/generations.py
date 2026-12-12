"""Post generation endpoints (stub).

Ownership: Owning features must raise ``not_found("generation")`` (or ``not_found("brand_kit")``)
for resources belonging to other users, and must never raise ``ApiError(403, ...)``.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from app.errors import NOT_IMPLEMENTED, ApiError
from app.schemas.common import error_responses, idempotency_key
from app.schemas.generations import GenerationCreate, GenerationOut

router = APIRouter(prefix="/api/v1/generations", tags=["generations"])


@router.post(
    "",
    status_code=202,
    response_model=GenerationOut,
    responses=error_responses(400, 401, 404, 409, 422, 429, 501),
)
def create_generation(
    payload: GenerationCreate,
    idem_key: Annotated[str | None, Depends(idempotency_key)] = None,
) -> GenerationOut:
    """Start an asynchronous post generation job."""
    _ = (payload, idem_key)
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.get(
    "/{generation_id}",
    response_model=GenerationOut,
    responses=error_responses(401, 404, 501),
)
def get_generation(generation_id: UUID) -> GenerationOut:
    """Poll the status of a post generation job."""
    _ = generation_id
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.post(
    "/{generation_id}/cancel",
    response_model=GenerationOut,
    responses=error_responses(401, 404, 409, 501),
)
def cancel_generation(generation_id: UUID) -> GenerationOut:
    """Cancel an in-progress post generation job."""
    _ = generation_id
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")
