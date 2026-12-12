"""User-scoped PostgREST and Storage client wrapper enforcing RLS per request (AU-R12)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated, Any, cast
from uuid import UUID

from fastapi import Depends, Request
from postgrest import AsyncPostgrestClient, AsyncRequestBuilder, AsyncRPCFilterRequestBuilder
from pydantic import SecretStr
from storage3 import AsyncStorageClient

from app.auth.deps import CurrentUser, get_current_user
from app.config import Settings


class UserDb:
    """Data-access wrapper executing PostgREST and Storage calls under the caller's JWT."""

    def __init__(self, supabase_url: str, publishable_key: str, access_token: SecretStr) -> None:
        base_url = supabase_url.rstrip("/")
        token = access_token.get_secret_value()
        headers = {
            "apikey": publishable_key,
            "Authorization": f"Bearer {token}",
        }
        self._postgrest = AsyncPostgrestClient(f"{base_url}/rest/v1", headers=headers)
        self.storage = AsyncStorageClient(f"{base_url}/storage/v1/", headers=headers)

    def table(self, name: str) -> AsyncRequestBuilder:
        """Return a PostgREST query builder scoped to the caller's JWT."""
        return self._postgrest.from_(name)

    def rpc(self, fn: str, params: dict[str, Any] | None = None) -> AsyncRPCFilterRequestBuilder:
        """Return a PostgREST RPC builder scoped to the caller's JWT."""
        return self._postgrest.rpc(fn, cast(dict[str, str], params or {}))

    async def aclose(self) -> None:
        """Close underlying HTTP sessions."""
        await self._postgrest.aclose()
        await self.storage.session.aclose()


def user_db_for(user_id: UUID, access_token: SecretStr, settings: Settings) -> UserDb:
    """Construct a user-scoped UserDb for background tasks running within token lifetime."""
    _ = user_id
    return UserDb(
        supabase_url=str(settings.supabase_url),
        publishable_key=settings.supabase_anon_key.get_secret_value(),
        access_token=access_token,
    )


async def get_user_db(
    request: Request,
    user: Annotated[CurrentUser, Depends(get_current_user)],
) -> AsyncIterator[UserDb]:
    """FastAPI dependency yielding a per-request UserDb bound to the verified caller."""
    settings: Settings = request.app.state.settings
    db = user_db_for(user.id, user.access_token, settings)
    try:
        yield db
    finally:
        await db.aclose()
