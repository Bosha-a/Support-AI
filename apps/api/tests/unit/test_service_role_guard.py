"""AST and source guard confining privileged service-role access (AU-R13, ADM-AC2, ADM-R1)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from app.security.service_role import ALLOWED_IMPORTERS

APP_ROOT = Path(__file__).resolve().parents[2] / "app"

_FORBIDDEN_KEY_STRINGS = (
    "supabase_service_role_key",
    "SUPABASE_SERVICE_ROLE_KEY",
    "service_role_key",
    "database_url",
    "DATABASE_URL",  # direct os.environ / os.getenv access
)

_FORBIDDEN_BYPASS_RE = re.compile(
    r"(bypassrls|set\s+(?:local\s+)?role\s+service_role|role\s*=\s*'admin')",
    re.IGNORECASE,
)

_FORBIDDEN_VAULT_SYMBOLS = (
    "vault.decrypted_secrets",
    "read_provider_key",
    "store_provider_key",
)


def _module_name_for_path(path: Path, app_root: Path) -> str:
    rel = path.relative_to(app_root.parent).with_suffix("")
    parts = list(rel.parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _is_allowed_importer(module_name: str) -> bool:
    if module_name == "app.security" or module_name.startswith("app.security."):
        return True
    return any(
        module_name == allowed or module_name.startswith(f"{allowed}.")
        for allowed in ALLOWED_IMPORTERS
    )


def _resolve_import_from(
    current_module: str, node: ast.ImportFrom, *, is_package: bool = False
) -> str | None:
    if node.level == 0:
        return node.module
    # In a package's __init__.py, the module *is* the package, so a single dot refers to
    # the module itself; in an ordinary module it refers to the containing package.
    module_parts = current_module.split(".")
    pkg_parts = module_parts if is_package else module_parts[:-1]
    up = node.level - 1
    if up > len(pkg_parts):
        return None
    base = pkg_parts[: len(pkg_parts) - up]
    if node.module:
        base.extend(node.module.split("."))
    return ".".join(base)


def scan_source_for_violations(
    source: str,
    *,
    module_name: str,
    rel_path: str,
) -> list[str]:
    """Check one Python source string against the three privileged-access rules."""
    violations: list[str] = []
    tree = ast.parse(source, filename=rel_path)

    # Rule 1: AST import guard for app.security.service_role
    if not _is_allowed_importer(module_name):
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name == "app.security.service_role" or alias.name.startswith(
                        "app.security.service_role."
                    ):
                        violations.append(
                            f"{rel_path}:{node.lineno}: forbidden import of {alias.name}"
                        )
            elif isinstance(node, ast.ImportFrom):
                resolved = _resolve_import_from(
                    module_name, node, is_package=rel_path.endswith("__init__.py")
                )
                if resolved == "app.security.service_role" or (
                    resolved == "app.security"
                    and any(alias.name == "service_role" for alias in node.names)
                ):
                    violations.append(
                        f"{rel_path}:{node.lineno}: forbidden import from app.security.service_role"
                    )

    # Rule 2: Service-role / database_url identifiers confined to app/config.py and app/security/
    in_config_or_security = rel_path == "app/config.py" or rel_path.startswith("app/security/")
    if not in_config_or_security:
        for lineno, line in enumerate(source.splitlines(), start=1):
            for forbidden in _FORBIDDEN_KEY_STRINGS:
                if forbidden in line:
                    violations.append(f"{rel_path}:{lineno}: forbidden reference to {forbidden!r}")

    # Rule 3: RLS bypass / admin role literals forbidden outside app/services/credentials/
    in_credentials_service = rel_path.startswith("app/services/credentials/") or (
        rel_path == "app/services/credentials.py"
    )
    if not in_credentials_service:
        for lineno, line in enumerate(source.splitlines(), start=1):
            match = _FORBIDDEN_BYPASS_RE.search(line)
            if match:
                violations.append(
                    f"{rel_path}:{lineno}: forbidden RLS bypass/admin token {match.group(1)!r}"
                )
            for vault_symbol in _FORBIDDEN_VAULT_SYMBOLS:
                if vault_symbol in line:
                    violations.append(
                        f"{rel_path}:{lineno}: forbidden Vault symbol {vault_symbol!r}"
                    )

    return violations


def test_app_modules_comply_with_privileged_access_guard_au_r13_adm_ac2() -> None:
    """AU-R13, ADM-AC2, ADM-R1: Only the three allowed modules may access service_role."""
    all_violations: list[str] = []
    py_files = sorted(APP_ROOT.rglob("*.py"))
    assert py_files

    for py_file in py_files:
        rel_path = py_file.relative_to(APP_ROOT.parent).as_posix()
        module_name = _module_name_for_path(py_file, APP_ROOT)
        source = py_file.read_text(encoding="utf-8")
        all_violations.extend(
            scan_source_for_violations(source, module_name=module_name, rel_path=rel_path)
        )

    assert not all_violations, "Privileged access guard violations:\n" + "\n".join(all_violations)


def test_guard_catches_synthetic_offenders_self_check() -> None:
    """Self-check: guard detects direct, relative, key-string, and bypass-SQL violations."""
    v1 = scan_source_for_violations(
        "from app.security import service_role\n",
        module_name="app.routers.brand_kits",
        rel_path="app/routers/brand_kits.py",
    )
    assert any("app/routers/brand_kits.py:1" in v for v in v1)

    v1_rel = scan_source_for_violations(
        "from ..security.service_role import get_service_client\n",
        module_name="app.routers.brand_kits",
        rel_path="app/routers/brand_kits.py",
    )
    assert any("app/routers/brand_kits.py:1" in v for v in v1_rel)

    v2 = scan_source_for_violations(
        "key = settings.supabase_service_role_key\n",
        module_name="app.routers.brand_kits",
        rel_path="app/routers/brand_kits.py",
    )
    assert any("supabase_service_role_key" in v for v in v2)

    v3 = scan_source_for_violations(
        'sql = "SET LOCAL ROLE service_role"\n',
        module_name="app.routers.brand_kits",
        rel_path="app/routers/brand_kits.py",
    )
    assert any("app/routers/brand_kits.py:1" in v for v in v3)

    v4 = scan_source_for_violations(
        'url = os.environ["DATABASE_URL"]\n',
        module_name="app.routers.brand_kits",
        rel_path="app/routers/brand_kits.py",
    )
    assert any("DATABASE_URL" in v for v in v4)

    v5 = scan_source_for_violations(
        'sql = "select private.read_provider_key($1, $2)"\n',
        module_name="app.routers.credentials",
        rel_path="app/routers/credentials.py",
    )
    assert any("read_provider_key" in v for v in v5)

    v6 = scan_source_for_violations(
        'sql = "select * from vault.decrypted_secrets"\n',
        module_name="app.routers.credentials",
        rel_path="app/routers/credentials.py",
    )
    assert any("vault.decrypted_secrets" in v for v in v6)


def test_guard_resolves_relative_imports_in_package_init_and_module() -> None:
    """`from ..security import service_role` resolves to app.security both in
    app/routers/__init__.py (package) and in app/routers/brand_kits.py (module); both
    are refused."""
    in_init = scan_source_for_violations(
        "from ..security import service_role\n",
        module_name="app.routers",
        rel_path="app/routers/__init__.py",
    )
    assert any("app/routers/__init__.py:1" in v for v in in_init)

    in_module = scan_source_for_violations(
        "from ..security import service_role\n",
        module_name="app.routers.brand_kits",
        rel_path="app/routers/brand_kits.py",
    )
    assert any("app/routers/brand_kits.py:1" in v for v in in_module)
