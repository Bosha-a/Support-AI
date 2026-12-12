"""Service-role client factories confined to the three authorized modules (AU-R13).

Authorized callers:
- ``app.services.credentials`` (``get_service_pg``)
- ``app.storage.signing`` (``get_service_client``)
- ``app.scripts.delete_account``
"""

from __future__ import annotations

import ssl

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


def database_ssl(settings: Settings) -> ssl.SSLContext | bool:
    """TLS for the credentials connection: verified for any remote host, off on loopback.

    asyncpg's default (``prefer``) encrypts only opportunistically and never checks the
    server certificate, while raw provider keys travel over this connection.
    """
    if not settings.database_requires_verified_tls():
        return False
    pem = (settings.database_ssl_root_cert or "").strip()
    if not pem:
        raise RuntimeError("DATABASE_SSL_ROOT_CERT is required for a non-local database")
    # create_default_context: CERT_REQUIRED and hostname checking (verify-full).
    return ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cadata=pem)


async def get_service_pg(settings: Settings) -> asyncpg.Pool:
    """Build an asyncpg connection pool for ``app.services.credentials`` only."""
    return await asyncpg.create_pool(
        dsn=settings.database_url.get_secret_value(),
        ssl=database_ssl(settings),
        statement_cache_size=0,
        min_size=1,
        max_size=5,
        command_timeout=5.0,
    )
