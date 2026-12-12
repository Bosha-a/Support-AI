"""Verify that generated API client types match the exported FastAPI OpenAPI schema."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    openapi_path = repo_root / "packages" / "api-client" / "openapi.json"
    uv_bin = shutil.which("uv") or "uv"
    pnpm_bin = shutil.which("pnpm") or "pnpm"
    git_bin = shutil.which("git") or "git"

    export_proc = subprocess.run(
        [uv_bin, "run", "--directory", "apps/api", "python", "-m", "app.export_openapi"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if export_proc.returncode != 0:
        print(export_proc.stderr, file=sys.stderr)
        return export_proc.returncode

    openapi_path.write_text(export_proc.stdout.replace("\r\n", "\n"), encoding="utf-8", newline="\n")

    gen_proc = subprocess.run(
        [pnpm_bin, "--filter", "@marketly/api-client", "generate"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if gen_proc.returncode != 0:
        print(gen_proc.stdout, file=sys.stderr)
        print(gen_proc.stderr, file=sys.stderr)
        return gen_proc.returncode

    diff_proc = subprocess.run(
        [git_bin, "diff", "--exit-code", "packages/api-client"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if diff_proc.returncode != 0:
        print("OpenAPI contract drift detected in packages/api-client:", file=sys.stderr)
        print(diff_proc.stdout, file=sys.stderr)
        return 1

    print("OpenAPI contract check passed (no drift).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
