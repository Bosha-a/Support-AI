"""Brand Kit and logo asset endpoints (stub).

Ownership: Owning features must raise ``not_found("brand_kit")`` or ``not_found("logo")``
for resources belonging to other users, and must never raise ``ApiError(403, ...)``.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Response, UploadFile

from app.errors import NOT_IMPLEMENTED, ApiError
from app.schemas.brand_kits import (
    BrandKitCreate,
    BrandKitOut,
    BrandKitUpdate,
    LogoKind,
    LogoOut,
)
from app.schemas.common import Page, PageParams, error_responses

router = APIRouter(prefix="/api/v1/brand-kits", tags=["brand-kits"])


@router.get(
    "",
    response_model=Page[BrandKitOut],
    responses=error_responses(400, 401, 422, 501),
)
def list_brand_kits(params: Annotated[PageParams, Depends()]) -> Page[BrandKitOut]:
    """List the caller's Brand Kits with cursor pagination."""
    _ = params
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.post(
    "",
    status_code=201,
    response_model=BrandKitOut,
    responses=error_responses(400, 401, 409, 422, 501),
)
def create_brand_kit(payload: BrandKitCreate) -> BrandKitOut:
    """Create a new Brand Kit."""
    _ = payload
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.get(
    "/{brand_kit_id}",
    response_model=BrandKitOut,
    responses=error_responses(401, 404, 501),
)
def get_brand_kit(brand_kit_id: UUID) -> BrandKitOut:
    """Get a single Brand Kit by ID."""
    _ = brand_kit_id
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.patch(
    "/{brand_kit_id}",
    response_model=BrandKitOut,
    responses=error_responses(400, 401, 404, 409, 422, 501),
)
def update_brand_kit(brand_kit_id: UUID, payload: BrandKitUpdate) -> BrandKitOut:
    """Update a Brand Kit."""
    _ = (brand_kit_id, payload)
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.delete(
    "/{brand_kit_id}",
    status_code=204,
    response_class=Response,
    responses=error_responses(401, 404, 501),
)
def delete_brand_kit(brand_kit_id: UUID) -> None:
    """Delete a Brand Kit."""
    _ = brand_kit_id
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.put(
    "/{brand_kit_id}/logos/{logo_kind}",
    response_model=LogoOut,
    responses=error_responses(400, 401, 404, 413, 415, 422, 501),
)
def put_brand_kit_logo(
    brand_kit_id: UUID,
    logo_kind: LogoKind,
    file: Annotated[UploadFile, File()],
) -> LogoOut:
    """Upload or replace a Brand Kit logo asset."""
    _ = (brand_kit_id, logo_kind, file)
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.delete(
    "/{brand_kit_id}/logos/{logo_kind}",
    status_code=204,
    response_class=Response,
    responses=error_responses(401, 404, 501),
)
def delete_brand_kit_logo(brand_kit_id: UUID, logo_kind: LogoKind) -> None:
    """Delete a Brand Kit logo asset."""
    _ = (brand_kit_id, logo_kind)
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")
