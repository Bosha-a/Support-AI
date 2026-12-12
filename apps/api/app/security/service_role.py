"""Service-role client factories confined to the three authorized modules (AU-R13).

Authorized callers:
- ``app.services.credentials`` (``get_service_pg``)
- ``app.storage.signing`` (``get_service_client``)
- ``app.scripts.delete_account``
"""

from __future__ import annotations

import asyncpg  # type: ignore[import-untyped]
from storage3 import AsyncStorageClient

from app.config import Settings

ALLOWED_IMPORTERS: tuple[str, ...] = (
    "app.services.credentials",
    "app.storage.signing",
    "app.scripts.delete_account",
)


def get_service_client(settings: Settings) -> AsyncStorageClient:
    """Build a service-role Storage client for ``app.storage.signing`` only."""
    service_key = settings.supabase_service_role_key.get_secret_value()
    storage_url = f"{str(settings.supabase_url).rstrip('/')}/storage/v1/"
    return AsyncStorageClient(
        storage_url,
        headers={
            "apiKey": service_key,
            "Authorization": f"Bearer {service_key}",
        },
    )


async def get_service_pg(settings: Settings) -> asyncpg.Pool:
    """Build an asyncpg connection pool for ``app.services.credentials`` only."""
    return await asyncpg.create_pool(
        dsn=settings.database_url.get_secret_value(),
        statement_cache_size=0,
        min_size=1,
        max_size=5,
        command_timeout=5.0,
    )
