"""Export deterministic OpenAPI JSON for the Marketly El Posts API."""

from __future__ import annotations

import json
import sys

from pydantic import AnyHttpUrl, SecretStr

from app.config import Settings
from app.main import create_app


def export_openapi_json() -> str:
    """Generate deterministic OpenAPI JSON using non-production placeholder settings."""
    # _env_file=None: a developer's local .env must not change (or break) the exported contract.
    settings = Settings(  # type: ignore[call-arg]  # _env_file is a BaseSettings init option
        _env_file=None,
        environment="development",
        supabase_url=AnyHttpUrl("http://127.0.0.1:54321"),
        supabase_anon_key=SecretStr("export-only-anon-key"),
        supabase_service_role_key=SecretStr("export-only-service-role-key"),
        database_url=SecretStr("postgresql://postgres:postgres@127.0.0.1:54322/postgres"),
        cors_origins=["http://localhost:3000"],
        git_sha="openapi-export",
    )
    app = create_app(settings)
    schema = app.openapi()
    return json.dumps(schema, sort_keys=True, indent=2) + "\n"


def main() -> int:
    sys.stdout.write(export_openapi_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
