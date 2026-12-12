"""End-to-end sentinel leakage proof across responses, logs, dumps, and Vault (SC-002)."""

from __future__ import annotations

import logging
import subprocess
from collections.abc import AsyncIterator, Awaitable, Callable

import httpx
import pytest

from app.config import Settings
from app.logging import install_redaction
from app.schemas.credentials import Provider
from app.services.credentials.store import CredentialStore, close_pool
from tests.integration.conftest import TestUser

pytestmark = [pytest.mark.integration, pytest.mark.security, pytest.mark.anyio]

_DB_CONTAINER = "supabase_db_marketly-el-posts"


def _build_sentinel() -> str:
    # Assembled at runtime so gitleaks does not flag the test source file, and ends
    # with a unique 8-char suffix that cannot collide with seeded UUIDs in pg_dump.
    return "sk-" + "TEST-SENTINEL-" + ("0" * 8) + "9K7M3P2Q"


@pytest.fixture(autouse=True)
async def _cleanup_store_pool() -> AsyncIterator[None]:
    yield
    await close_pool()


async def test_sentinel_key_never_leaks_across_stack_key_ac1_key_ac2_key_ac3(
    api: httpx.AsyncClient,
    integration_settings: Settings,
    create_user: Callable[..., Awaitable[TestUser]],
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Prove sentinel never appears in HTTP bodies/headers, DEBUG logs, public dump, or user B."""
    sentinel = _build_sentinel()
    tail8 = sentinel[-8:]
    user_a = await create_user()
    user_b = await create_user()
    store = CredentialStore(integration_settings)

    # The production wiring only: no filter is added by hand, so a gap in
    # install_redaction() fails this test.
    install_redaction()

    caplog.set_level(logging.DEBUG)
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logging.getLogger(name).setLevel(logging.DEBUG)

    headers_a = {"Authorization": f"Bearer {user_a.token}"}
    headers_b = {"Authorization": f"Bearer {user_b.token}"}

    # Step 1: Save, verify, and inspect status while key is in Vault.
    responses: list[httpx.Response] = []

    # Error path first: the sentinel sent to the wrong provider is refused without echo.
    wrong_provider = await api.put(
        "/api/v1/credentials/gemini",
        headers=headers_a,
        json={"api_key": sentinel},
    )
    responses.append(wrong_provider)
    assert wrong_provider.status_code == 422
    assert wrong_provider.json()["error"]["code"] == "credentials.bad_format"

    put_resp = await api.put(
        "/api/v1/credentials/openai",
        headers=headers_a,
        json={"api_key": sentinel},
    )
    responses.append(put_resp)
    assert put_resp.status_code == 200
    assert put_resp.json()["status"] == "valid"

    verify_resp = await api.post("/api/v1/credentials/openai/verify", headers=headers_a)
    responses.append(verify_resp)
    assert verify_resp.status_code == 200
    assert verify_resp.json()["status"] == "valid"

    get_a = await api.get("/api/v1/credentials", headers=headers_a)
    responses.append(get_a)
    assert get_a.status_code == 200

    # Step 2: Public schema dump must not contain the sentinel or tail8.
    dump_proc = subprocess.run(
        [
            "docker",
            "exec",
            _DB_CONTAINER,
            "pg_dump",
            "-U",
            "postgres",
            "-d",
            "postgres",
            "--data-only",
            "--schema=public",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert sentinel not in dump_proc.stdout
    assert tail8 not in dump_proc.stdout

    # Step 4: Stored ciphertext in vault.secrets must not equal plaintext sentinel.
    secret_name = f"provider_key:{user_a.id}:openai"
    vault_proc = subprocess.run(
        [
            "docker",
            "exec",
            _DB_CONTAINER,
            "psql",
            "-U",
            "postgres",
            "-d",
            "postgres",
            "-t",
            "-A",
            "-c",
            f"select secret from vault.secrets where name = '{secret_name}';",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    encrypted_value = vault_proc.stdout.strip()
    assert encrypted_value != ""
    assert encrypted_value != sentinel
    assert sentinel not in encrypted_value

    # Step 5: Cross-user isolation — B cannot retrieve or see A's key.
    get_b = await api.get("/api/v1/credentials", headers=headers_b)
    responses.append(get_b)
    assert get_b.status_code == 200
    openai_b = next(item for item in get_b.json()["items"] if item["provider"] == "openai")
    assert openai_b["configured"] is False
    assert await store.read(user_b.id, Provider.OPENAI) is None

    # Delete via HTTP endpoint and confirm Vault secret is gone.
    del_resp = await api.delete("/api/v1/credentials/openai", headers=headers_a)
    responses.append(del_resp)
    assert del_resp.status_code == 204
    assert await store.read(user_a.id, Provider.OPENAI) is None

    # Assert HTTP bodies + headers never leak sentinel or its tail.
    for resp in responses:
        assert sentinel not in resp.text
        assert tail8 not in resp.text
        for h_name, h_val in resp.headers.items():
            assert sentinel not in h_name and sentinel not in h_val
            assert tail8 not in h_name and tail8 not in h_val

    # Step 3: Captured DEBUG logs (root + uvicorn) must never contain sentinel or tail8.
    assert sentinel not in caplog.text
    assert tail8 not in caplog.text
    for record in caplog.records:
        formatted = record.getMessage()
        assert sentinel not in formatted
        assert tail8 not in formatted
