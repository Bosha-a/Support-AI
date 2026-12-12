"""Export deterministic OpenAPI JSON for the Marketly El Posts API."""

from __future__ import annotations

import json
import sys

from app.config import openapi_export_settings
from app.main import create_app


def export_openapi_json() -> str:
    """Generate deterministic OpenAPI JSON using non-production placeholder settings."""
    # _env_file=None: a developer's local .env must not change (or break) the exported contract.
    app = create_app(openapi_export_settings())
    schema = app.openapi()
    return json.dumps(schema, sort_keys=True, indent=2) + "\n"


def main() -> int:
    sys.stdout.write(export_openapi_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
