"""Fail CI if packages/api-client/openapi.json changed without updating docs/api-changelog.md."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

CONTRACT_PATH = "packages/api-client/openapi.json"
CHANGELOG_PATH = "docs/api-changelog.md"


def evaluate_changelog_requirement(changed_files: Sequence[str]) -> tuple[bool, str]:
    """Check whether a contract change is accompanied by an API changelog update."""
    normalized: dict[str, str] = {}
    for entry in changed_files:
        if not entry.strip():
            continue
        status, _, path = entry.partition("\t")
        if not path:  # plain path without a status: treat as modified
            status, path = "M", entry
        normalized[path.replace("\\", "/").strip()] = status.strip()[:1]
    if CONTRACT_PATH not in normalized:
        return True, "OpenAPI contract unchanged."
    if normalized.get(CHANGELOG_PATH, "D") != "D":
        return True, "OpenAPI contract and API changelog both updated."
    return (
        False,
        f"{CONTRACT_PATH} changed without updating {CHANGELOG_PATH}. "
        "Add an entry describing the contract change.",
    )


def list_changed_files(base_ref: str, repo_root: Path) -> list[str]:
    """Return paths changed between base_ref and HEAD."""
    git_bin = shutil.which("git") or "git"
    proc = subprocess.run(
        [git_bin, "diff", "--name-status", "--no-renames", f"{base_ref}...HEAD"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or f"git diff failed against {base_ref}")
    return [line.strip("\r\n") for line in proc.stdout.splitlines() if line.strip()]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base",
        default="origin/main",
        help="Git base ref to diff against HEAD (default: origin/main).",
    )
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parents[2]
    try:
        changed = list_changed_files(args.base, repo_root)
    except RuntimeError as exc:
        print(f"Changelog check error: {exc}", file=sys.stderr)
        return 1

    ok, message = evaluate_changelog_requirement(changed)
    stream = sys.stdout if ok else sys.stderr
    print(message, file=stream)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
