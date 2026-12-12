# ADR-0001: Repository Toolchain, Package Management, Linters, and Secret Scanning

- **Status**: Accepted
- **Date**: 2026-12-11
- **Deciders**: Repository owner
- **Related Specs**: `001-repo-ci-environments` (Research R1, R3, R5, R11)

## Context

The Marketly El Posts Constitution mandates a Next.js TypeScript frontend (14.x at the time; supported major since v1.1.0, see ADR-0004), a Python/FastAPI backend, and Supabase (Article I.1–I.3), pinned version-controlled dependencies (Article VII.5), environment-based configuration validation (Article VII.4), and documented technology approvals (Article I.8). Local development is Windows-only using PowerShell, while CI runs on Linux (`ubuntu-latest`) using cross-platform tooling.

## Decision

Adopt the following core toolchain with exact pins and committed lockfiles:

1. **Node.js & JavaScript Package Management**:
   - **Node.js 24 LTS** (`engines.node: ">=24 <25"`), with a documented fallback to **Node.js 22 LTS** if `next build` / `next start` on the pinned Next.js version exhibits runtime incompatibility on Node 24.
   - **pnpm 9** (`packageManager: "pnpm@9.x"`), activated through Corepack so Windows developer environments and CI share the same package manager version.
   - Root `pnpm-workspace.yaml` managing `apps/*` and `packages/*`, with `pnpm-lock.yaml` committed.
2. **Python & Backend Tooling (`apps/api`)**:
   - **Python 3.12** managed via **uv**, with `uv.lock` committed.
   - **pydantic-settings** for strict startup configuration validation (`python -m app --check-config`).
   - **ruff** (`ruff check` and `ruff format --check`) for linting and formatting.
   - **mypy** (`mypy --strict app`) for static type checking.
   - **pytest** for automated unit and contract tests.
3. **CI Scripting Toolchain (`scripts/ci`)**:
   - Isolated **uv** project (`scripts/ci/pyproject.toml` + `scripts/ci/uv.lock`) on Python 3.12 with exact pins for **pyyaml**, **jsonschema**, **httpx**, **pip-audit**, and **pytest**. All CI helper commands run via `uv run --project scripts/ci`.
4. **Database CLI**:
   - **Supabase CLI** (`supabase`) pinned to an exact version as a root `devDependency` in `package.json`, invoked locally via `pnpm exec supabase`. CI installs the **same version** through `supabase/setup-cli` (`version:` in `ci.yml`), which avoids a full `pnpm install` in the database job; the two pins must be changed together.
5. **Secret Scanning**:
   - **gitleaks** (paired with `.gitleaks.toml` custom rules for `sk-`, `sk-proj-`, `AIza`, and JWT patterns) alongside GitHub Secret Scanning with Push Protection.

## Consequences

- Every developer and CI job uses identical tool versions derived from committed manifests and lockfiles.
- Installs in CI use `--frozen-lockfile` / `--frozen`, failing fast if a lockfile is out of date.
- Next.js support on Node 24 LTS must be verified (re-verified with 15.5.29, see ADR-0004) during workspace scaffolding; any fallback to Node 22 LTS requires updating this ADR and `package.json` together.
- Keeping `scripts/ci` in its own uv project isolates CI helper dependencies from the FastAPI runtime image.

## Alternatives Considered

- **npm or Yarn workspaces**: slower installs and weaker monorepo `--filter` ergonomics than pnpm 9.
- **Poetry or pip-tools**: slower resolution and no unified Python toolchain + lockfile workflow comparable to `uv`.
- **Global Supabase CLI (Scoop / Homebrew)**: introduces per-machine version drift between local Windows hosts and Linux CI.
- **flake8 + black + isort**: replaced by `ruff` for single-tool speed and consistency.
- **pyright**: strong type checker, but `mypy --strict` integrates directly with Pydantic plugins and models.
- **TruffleHog**: comparable secret detection, but `gitleaks` offers simpler repository-level `.gitleaks.toml` rule extension.
