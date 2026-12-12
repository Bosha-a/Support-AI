"""Service-role client factories confined to the three authorized modules (AU-R13).

Note: Feature 005 adds ``get_service_pg()`` here for Vault-backed credential storage.
"""

from __future__ import annotations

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
