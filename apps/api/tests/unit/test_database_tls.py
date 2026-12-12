"""The credentials connection uses verified TLS for any non-local database."""

from __future__ import annotations

import ssl
from pathlib import Path

import certifi
import pytest

from app.config import Settings
from app.security.service_role import database_ssl


def _settings(database_url: str, root_cert: str | None) -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="development",
        supabase_url="http://127.0.0.1:54321",  # type: ignore[arg-type]
        supabase_anon_key="anon-key",  # type: ignore[arg-type]
        supabase_service_role_key="service-role-key",  # type: ignore[arg-type]
        database_url=database_url,  # type: ignore[arg-type]
        cors_origins=["http://localhost:3000"],
        database_ssl_root_cert=root_cert,
    )


def _one_real_ca_pem() -> str:
    bundle = Path(certifi.where()).read_text(encoding="utf-8")
    end = "-----END CERTIFICATE-----"
    return bundle.split(end, 1)[0] + end + "\n"


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "[::1]"])
def test_loopback_database_uses_no_tls(host: str) -> None:
    assert database_ssl(_settings(f"postgresql://p:p@{host}:54322/postgres", None)) is False


def test_remote_database_uses_verify_full_with_the_configured_root() -> None:
    ctx = database_ssl(
        _settings("postgresql://p:p@db.example.supabase.co:5432/postgres", _one_real_ca_pem())
    )
    assert isinstance(ctx, ssl.SSLContext)
    assert ctx.verify_mode == ssl.CERT_REQUIRED
    assert ctx.check_hostname is True
    # Only the configured root is trusted, not the system store.
    assert len(ctx.get_ca_certs()) == 1


def test_remote_database_without_root_cert_is_refused() -> None:
    settings = _settings("postgresql://p:p@127.0.0.1:54322/postgres", None)
    remote = settings.model_copy(
        update={
            "database_url": settings.database_url.__class__("postgresql://p:p@db.example.com/x")
        }
    )
    with pytest.raises(RuntimeError, match="DATABASE_SSL_ROOT_CERT"):
        database_ssl(remote)
