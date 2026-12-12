# Runbook: Database Migrations and Schema Safety

All schema, grant, and RLS policy changes in Marketly El Posts follow strict forward-only migration rules (`FR-010`, `FR-011`, `FR-012`).

## Core Rules

1. **Migrations only — never edit schemas in the Supabase Dashboard**:
   - Every database change MUST be delivered as a new SQL file under `supabase/migrations/` and applied via `supabase db push` (staging/production) or `supabase db reset` (local).
   - Manual schema edits in staging or production dashboards are strictly forbidden.
2. **Immutable history**:
   - Once a migration file is merged to `main`, it MUST NEVER be modified, renamed, or deleted.
3. **Naming and chronological order**:
   - Every migration filename MUST match `^\d{14}_[a-z0-9_]+\.sql$` and sort strictly after the newest migration already on the base branch.
4. **Expand, then contract**:
   - Migrations MUST remain forward-only and compatible with the currently running release.
   - Destructive operations (`DROP TABLE`, `DROP COLUMN`, `ALTER COLUMN ... TYPE`, `RENAME`, `TRUNCATE`) MUST NOT appear in the same release that removes code references. They may only run in a subsequent release and MUST include a `-- contract: <reason>` comment line naming the release that stopped using the object.
5. **Policy tests travel with schema changes**:
   - Any PR that adds or alters a table or policy in `public` or `storage` (`CREATE TABLE`, `ALTER TABLE`, `CREATE POLICY`, `ALTER POLICY`, including unqualified table names, which land in `public`) MUST also add or update pgTAP tests under `supabase/tests/`.
6. **No RLS bypass or anonymous exposure**:
   - Migrations MUST NOT contain `BYPASSRLS`, `DISABLE ROW LEVEL SECURITY`, policies targeting `anon`, `USING (true)` or `WITH CHECK (true)` on user tables, or `GRANT ... TO anon` / `GRANT ... TO public` (PUBLIC includes `anon`).
7. **Functions in `public` are not callable by default; `private` needs `USAGE` for `service_role`**:
   - PostgREST exposes every `public` function at `/rest/v1/rpc/<name>`, and PostgreSQL lets PUBLIC execute new functions. Each new function in `public` MUST `revoke execute on function … from public, anon, authenticated;`, then `grant execute … to authenticated` only if signed-in users should call it.
   - `supabase/tests/014_grants_and_policies.test.sql` fails while any `public` function is executable by `anon` or `authenticated`, so a function meant for users also needs that test's allowlist updated in the same PR.
   - Schema `private` has no `USAGE` grant for `service_role` by default: migrations adding privileged functions there must ensure `grant usage on schema private to service_role;` and explicitly `revoke all … from public, anon, authenticated; grant execute … to service_role;`.

## Local Workflow

With Docker Desktop running and Node 24 on `PATH`:

```powershell
# Reset local database from scratch, apply all migrations, and load seed.sql
pnpm dev:reset-db
# or directly:
pnpm exec supabase db reset

# Run all pgTAP tests under supabase/tests/
pnpm exec supabase test db

# Run RLS, grant, and migration-rule CI checks locally
uv run --project scripts/ci python scripts/ci/check_rls.py
uv run --project scripts/ci python scripts/ci/check_migrations.py --base origin/main
```

## Schema Drift Detection

In the staging and production deployment pipeline (feature `016`), `supabase db diff --linked` runs before release and **fails if any diff is non-empty**, catching out-of-band dashboard edits immediately (`FR-010`).
