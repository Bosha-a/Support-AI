"""Guard failing if any platform AI provider key exists in Settings or app code (KEY-R9)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from app.config import Settings

APP_ROOT = Path(__file__).resolve().parents[2] / "app"
_FORBIDDEN_PLATFORM_KEY_RE = re.compile(r"(openai|gemini|google).*(key|token)", re.IGNORECASE)


def _scan_for_platform_env_reads(source: str, rel_path: str) -> list[str]:
    violations: list[str] = []
    tree = ast.parse(source, filename=rel_path)

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and (
            (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "getenv"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
                and _FORBIDDEN_PLATFORM_KEY_RE.search(node.args[0].value)
            )
            or (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "get"
                and isinstance(node.func.value, ast.Attribute)
                and node.func.value.attr == "environ"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
                and _FORBIDDEN_PLATFORM_KEY_RE.search(node.args[0].value)
            )
        ):
            arg_val = node.args[0].value
            violations.append(
                f"{rel_path}:{node.lineno}: forbidden platform key env lookup {arg_val!r}"
            )
        elif (
            isinstance(node, ast.Subscript)
            and isinstance(node.value, ast.Attribute)
            and node.value.attr == "environ"
            and isinstance(node.slice, ast.Constant)
            and isinstance(node.slice.value, str)
            and _FORBIDDEN_PLATFORM_KEY_RE.search(node.slice.value)
        ):
            slice_val = node.slice.value
            violations.append(
                f"{rel_path}:{node.lineno}: forbidden platform key env subscript {slice_val!r}"
            )

    return violations


def test_settings_has_no_platform_provider_key_fields_key_r9() -> None:
    """KEY-R9: Settings must never declare a platform OpenAI/Gemini/Google key or token."""
    offending = [name for name in Settings.model_fields if _FORBIDDEN_PLATFORM_KEY_RE.search(name)]
    assert offending == [], f"Forbidden platform key fields on Settings: {offending}"


def test_app_modules_never_read_platform_provider_keys_from_env_key_r9() -> None:
    """KEY-R9: No app module may read OpenAI/Gemini/Google keys from os.environ/os.getenv."""
    violations: list[str] = []
    for py_file in sorted(APP_ROOT.rglob("*.py")):
        rel_path = py_file.relative_to(APP_ROOT.parent).as_posix()
        source = py_file.read_text(encoding="utf-8")
        violations.extend(_scan_for_platform_env_reads(source, rel_path))

    assert violations == [], "Platform provider key env lookups found:\n" + "\n".join(violations)


def test_platform_key_scanner_catches_synthetic_offenders() -> None:
    """Self-check: scanner detects os.getenv and os.environ platform key reads."""
    v1 = _scan_for_platform_env_reads(
        'import os\nx = os.getenv("OPENAI_API_KEY")\n',
        "app/services/bad.py",
    )
    v2 = _scan_for_platform_env_reads(
        'import os\nx = os.environ["GEMINI_API_KEY"]\n',
        "app/services/bad.py",
    )
    assert len(v1) == 1
    assert len(v2) == 1
