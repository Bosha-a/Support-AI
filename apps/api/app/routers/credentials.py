"""Provider credential endpoints (stub)."""

from __future__ import annotations

from fastapi import APIRouter, Response

from app.errors import NOT_IMPLEMENTED, ApiError
from app.schemas.common import error_responses
from app.schemas.credentials import CredentialPut, CredentialsOut, CredentialStatus, Provider

router = APIRouter(prefix="/api/v1/credentials", tags=["credentials"])


@router.get("", response_model=CredentialsOut, responses=error_responses(401, 501))
def list_credentials() -> CredentialsOut:
    """List credential statuses across supported providers."""
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.put(
    "/{provider}",
    response_model=CredentialStatus,
    responses=error_responses(400, 401, 404, 422, 502, 501),
)
def put_credential(provider: Provider, payload: CredentialPut) -> CredentialStatus:
    """Store and verify a provider API key."""
    _ = (provider, payload)
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.post(
    "/{provider}/verify",
    response_model=CredentialStatus,
    responses=error_responses(401, 404, 409, 502, 501),
)
def verify_credential(provider: Provider) -> CredentialStatus:
    """Verify an existing stored provider API key."""
    _ = provider
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")


@router.delete(
    "/{provider}",
    status_code=204,
    response_class=Response,
    responses=error_responses(401, 404, 501),
)
def delete_credential(provider: Provider) -> None:
    """Delete a stored provider API key."""
    _ = provider
    raise ApiError(501, NOT_IMPLEMENTED, "Not implemented yet.")
