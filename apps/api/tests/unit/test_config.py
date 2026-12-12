from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings

API_DIR = Path(__file__).resolve().parents[2]


def _base_env(**overrides: str) -> dict[str, str]:
    env: dict[str, str] = {
        "ENVIRONMENT": "development",
        "SUPABASE_URL": "http://127.0.0.1:54321",
        "SUPABASE_ANON_KEY": "test-anon-key-value",
        "SUPABASE_SERVICE_ROLE_KEY": "super-secret-service-role-value",
        "DATABASE_URL": "postgresql://postgres:supersecretdbpass@127.0.0.1:54322/postgres",
        "CORS_ORIGINS": "http://localhost:3000",
        "JWT_MODE": "jwks",
        "CAPTION_TIMEOUT_S": "60",
        "IMAGE_TIMEOUT_S": "120",
        "FAKE_PROVIDERS": "false",
        "GIT_SHA": "abc1234",
    }
    env.update(overrides)
    return env


def test_missing_supabase_url_exits_2_and_names_variable_without_values(
    tmp_path: Path,
) -> None:
    """MR-AC4: missing SUPABASE_URL exits 2, names variable, and leaks no values."""
    env = os.environ.copy()
    for key in list(env.keys()):
        if key in _base_env() or key in {"SUPABASE_JWT_SECRET", "SENTRY_DSN"}:
            env.pop(key, None)
    env.update(_base_env())
    env.pop("SUPABASE_URL")

    proc = subprocess.run(
        [sys.executable, "-m", "app", "--check-config"],
        cwd=tmp_path,
        env={**env, "PYTHONPATH": str(API_DIR)},
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 2
    assert "SUPABASE_URL" in proc.stderr
    assert "super-secret-service-role-value" not in proc.stderr
    assert "supersecretdbpass" not in proc.stderr
    assert "test-anon-key-value" not in proc.stderr


def test_fake_providers_rejected_in_production() -> None:
    """FAKE_PROVIDERS=true must be rejected when ENVIRONMENT=production."""
    with pytest.raises(ValidationError, match="FAKE_PROVIDERS"):
        Settings(
            _env_file=None,
            environment="production",
            supabase_url="https://example.supabase.co",
            supabase_anon_key="anon-key",
            supabase_service_role_key="service-role-key",
            database_url="postgresql://user:pass@db.example.com:5432/postgres",
            cors_origins="https://app.marketly.example",
            fake_providers=True,
        )


def test_invalid_cors_origins_rejected() -> None:
    """CORS_ORIGINS requires at least one valid absolute http(s) origin."""
    with pytest.raises(ValidationError, match=r"(?i)cors_origins"):
        Settings(
            _env_file=None,
            environment="development",
            supabase_url="http://127.0.0.1:54321",
            supabase_anon_key="anon-key",
            supabase_service_role_key="service-role-key",
            database_url="postgresql://postgres:postgres@127.0.0.1:54322/postgres",
            cors_origins="not-an-origin",
        )


def test_check_config_prints_ok_with_environment(tmp_path: Path) -> None:
    """Valid config exits 0 and prints `config ok (<ENVIRONMENT>)`."""
    env = os.environ.copy()
    env.update(_base_env(ENVIRONMENT="staging"))

    proc = subprocess.run(
        [sys.executable, "-m", "app", "--check-config"],
        cwd=tmp_path,
        env={**env, "PYTHONPATH": str(API_DIR)},
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode == 0
    assert proc.stdout.strip() == "config ok (staging)"


def test_verify_timeout_s_default_and_bounds() -> None:
    """verify_timeout_s defaults to 8.0, accepts <= 10, and rejects <= 0 or > 10."""
    base_kwargs: dict[str, object] = {
        "_env_file": None,
        "environment": "development",
        "supabase_url": "http://127.0.0.1:54321",
        "supabase_anon_key": "anon-key",
        "supabase_service_role_key": "service-role-key",
        "database_url": "postgresql://postgres:postgres@127.0.0.1:54322/postgres",
        "cors_origins": "http://localhost:3000",
    }
    default_cfg = Settings(**base_kwargs)  # type: ignore[arg-type]
    assert default_cfg.verify_timeout_s == 8.0

    upper_cfg = Settings(**base_kwargs, verify_timeout_s=10.0)  # type: ignore[arg-type]
    assert upper_cfg.verify_timeout_s == 10.0

    for bad_timeout in (0, -1.0, 10.5):
        with pytest.raises(ValidationError, match="verify_timeout_s"):
            Settings(**base_kwargs, verify_timeout_s=bad_timeout)  # type: ignore[arg-type]


def _remote_db_settings(**extra: object) -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        environment="staging",
        supabase_url="https://example.supabase.co",  # type: ignore[arg-type]
        supabase_anon_key="anon-key",  # type: ignore[arg-type]
        supabase_service_role_key="service-role-key",  # type: ignore[arg-type]
        database_url="postgresql://user:pass@db.example.supabase.co:5432/postgres",  # type: ignore[arg-type]
        cors_origins="https://app.marketly.example",  # type: ignore[arg-type]
        **extra,  # type: ignore[arg-type]
    )


def test_remote_database_requires_ssl_root_cert() -> None:
    """Provider keys cross this connection, so a remote database needs verified TLS."""
    with pytest.raises(ValidationError, match="DATABASE_SSL_ROOT_CERT"):
        _remote_db_settings()
    with pytest.raises(ValidationError, match="DATABASE_SSL_ROOT_CERT"):
        _remote_db_settings(database_ssl_root_cert="   ")


def test_remote_database_with_root_cert_and_loopback_without_are_accepted() -> None:
    settings = _remote_db_settings(database_ssl_root_cert="-----BEGIN CERTIFICATE-----...")
    assert settings.database_requires_verified_tls() is True

    local = Settings(_env_file=None, **{k.lower(): v for k, v in _base_env().items()})  # type: ignore[arg-type]
    assert local.database_requires_verified_tls() is False
