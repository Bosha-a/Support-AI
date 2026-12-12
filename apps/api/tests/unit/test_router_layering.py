"""AST-based layering checks for API routers (FR-013, research.md R15)."""

from __future__ import annotations

import ast
from pathlib import Path

ROUTERS_DIR = Path(__file__).resolve().parents[2] / "app" / "routers"
FORBIDDEN_MODULE_PREFIXES = (
    "app.repositories",
    "app.providers",
    "app.security",
    "app.db",
    "app.storage",
)
ROUTE_METHODS = {"get", "post", "put", "patch", "delete", "options", "head"}


def _is_forbidden_import(module_name: str) -> bool:
    return any(
        module_name == prefix or module_name.startswith(f"{prefix}.")
        for prefix in FORBIDDEN_MODULE_PREFIXES
    )


def _is_204_status(call: ast.Call) -> bool:
    for kw in call.keywords:
        if kw.arg == "status_code" and isinstance(kw.value, ast.Constant):
            return kw.value.value == 204
    return False


def _has_response_model(call: ast.Call) -> bool:
    return any(kw.arg == "response_model" and kw.value is not None for kw in call.keywords)


def test_routers_do_not_import_data_or_provider_layers_fr_013() -> None:
    """FR-013: Routers must not import repositories, providers, security, db, or storage."""
    router_files = sorted(ROUTERS_DIR.glob("*.py"))
    assert router_files, "Expected at least one router file"

    for router_file in router_files:
        tree = ast.parse(router_file.read_text(encoding="utf-8"), filename=str(router_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not _is_forbidden_import(alias.name), (
                        f"{router_file.name}: forbidden import {alias.name}"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not _is_forbidden_import(node.module), (
                    f"{router_file.name}: forbidden import from {node.module}"
                )


def test_every_route_declares_response_model_unless_204_fr_013() -> None:
    """FR-013: Every route handler declares response_model unless status_code=204."""
    router_files = sorted(ROUTERS_DIR.glob("*.py"))
    for router_file in router_files:
        tree = ast.parse(router_file.read_text(encoding="utf-8"), filename=str(router_file))
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for dec in node.decorator_list:
                if (
                    isinstance(dec, ast.Call)
                    and isinstance(dec.func, ast.Attribute)
                    and dec.func.attr in ROUTE_METHODS
                ):
                    if _is_204_status(dec):
                        continue
                    assert _has_response_model(dec), (
                        f"{router_file.name}:{node.name} must declare response_model"
                    )
