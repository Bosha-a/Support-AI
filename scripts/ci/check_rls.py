"""Verify that every table in the public schema has Row Level Security enabled."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

RLS_QUERY = """
SELECT c.relname
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relkind IN ('r', 'p')
  AND NOT c.relrowsecurity
ORDER BY c.relname;
""".strip()


def _resolve_db_url() -> str | None:
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    proc = subprocess.run(
        ["pnpm", "exec", "supabase", "status", "-o", "env"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        return None
    for line in proc.stdout.splitlines():
        if line.startswith("DB_URL="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


def _run_query_with_psql(db_url: str) -> str:
    proc = subprocess.run(
        ["psql", db_url, "-t", "-A", "-c", RLS_QUERY],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "psql failed")
    return proc.stdout


def _run_query_with_docker() -> str:
    ps_proc = subprocess.run(
        ["docker", "ps", "--filter", "name=supabase_db_", "--format", "{{.Names}}"],
        capture_output=True,
        text=True,
        check=False,
    )
    container = next((line.strip() for line in ps_proc.stdout.splitlines() if line.strip()), "")
    if not container:
        raise RuntimeError("No running supabase_db_* container found and psql is not installed.")
    proc = subprocess.run(
        [
            "docker",
            "exec",
            container,
            "psql",
            "-U",
            "postgres",
            "-d",
            "postgres",
            "-t",
            "-A",
            "-c",
            RLS_QUERY,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "docker exec psql failed")
    return proc.stdout


def main() -> int:
    try:
        db_url = _resolve_db_url()
        if db_url and shutil.which("psql"):
            raw = _run_query_with_psql(db_url)
        else:
            raw = _run_query_with_docker()
    except RuntimeError as exc:
        print(f"RLS check failed to query database: {exc}", file=sys.stderr)
        return 1

    tables = [line.strip() for line in raw.splitlines() if line.strip()]
    if tables:
        print("Public tables without Row Level Security enabled:", file=sys.stderr)
        for table in tables:
            print(f"  - public.{table}", file=sys.stderr)
        return 1

    print("RLS check passed: all public tables have row level security enabled.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
