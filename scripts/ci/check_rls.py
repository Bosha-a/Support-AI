"""Verify that every public table has RLS enabled and holds no unsafe grants."""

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

PRIVILEGE_QUERY = """
SELECT r.role_name, p.priv, c.relname
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
CROSS JOIN (
  VALUES
    ('anon', 'SELECT'),
    ('anon', 'INSERT'),
    ('anon', 'UPDATE'),
    ('anon', 'DELETE'),
    ('anon', 'TRUNCATE'),
    ('anon', 'REFERENCES'),
    ('anon', 'TRIGGER'),
    ('anon', 'MAINTAIN'),
    ('authenticated', 'TRUNCATE'),
    ('authenticated', 'REFERENCES'),
    ('authenticated', 'TRIGGER'),
    ('authenticated', 'MAINTAIN')
) AS p(role_name, priv)
JOIN (VALUES ('anon'), ('authenticated')) AS r(role_name)
  ON r.role_name = p.role_name
WHERE n.nspname = 'public'
  AND c.relkind IN ('r', 'p')
  AND has_table_privilege(r.role_name, c.oid, p.priv)
ORDER BY c.relname, r.role_name, p.priv;
""".strip()


def _resolve_db_url() -> str | None:
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    pnpm_bin = shutil.which("pnpm") or "pnpm"
    proc = subprocess.run(
        [pnpm_bin, "exec", "supabase", "status", "-o", "env"],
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


def _run_query_with_psql(db_url: str, query: str) -> str:
    proc = subprocess.run(
        ["psql", db_url, "-t", "-A", "-F", "|", "-c", query],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "psql failed")
    return proc.stdout


def _run_query_with_docker(query: str) -> str:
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
            "-F",
            "|",
            "-c",
            query,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "docker exec psql failed")
    return proc.stdout


def _query(db_url: str | None, query: str) -> str:
    if db_url and shutil.which("psql"):
        return _run_query_with_psql(db_url, query)
    return _run_query_with_docker(query)


def main() -> int:
    try:
        db_url = _resolve_db_url()
        raw_rls = _query(db_url, RLS_QUERY)
        raw_privs = _query(db_url, PRIVILEGE_QUERY)
    except RuntimeError as exc:
        print(f"RLS check failed to query database: {exc}", file=sys.stderr)
        return 1

    tables = [line.strip() for line in raw_rls.splitlines() if line.strip()]
    priv_violations: list[str] = []
    for line in raw_privs.splitlines():
        cleaned = line.strip()
        if not cleaned:
            continue
        role_name, priv, table_name = cleaned.split("|", 2)
        priv_violations.append(f"{role_name} has {priv} on public.{table_name}")

    failed = False
    if tables:
        failed = True
        print("Public tables without Row Level Security enabled:", file=sys.stderr)
        for table in tables:
            print(f"  - public.{table}", file=sys.stderr)

    if priv_violations:
        failed = True
        print("Unsafe table privileges detected:", file=sys.stderr)
        for violation in priv_violations:
            print(f"  - {violation}", file=sys.stderr)

    if failed:
        return 1

    print("RLS and grant check passed: all public tables have RLS enabled and safe grants.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
