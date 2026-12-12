# ADR-0003: Shared API Type Generation (`openapi-typescript`)

- **Status**: Accepted
- **Date**: 2026-12-11
- **Deciders**: Repository owner
- **Related Specs**: `001-repo-ci-environments` (Research R15)

## Context

Constitution Article VI establishes FastAPI's OpenAPI specification as the source of truth for backend API contracts and requires frontend and backend schemas to remain aligned. Feature `001-repo-ci-environments` requires an automated API contract drift check (`contract-drift`, MR-AC5) runnable immediately against `/api/v1/health`, before the full endpoint catalog and typed fetch client are added in feature `002-api-contract-conventions`.

## Decision

Adopt **`openapi-typescript`** (pinned to an exact version in `packages/api-client/package.json`) to generate TypeScript schema declarations (`packages/api-client/src/schema.d.ts`) from the deterministic OpenAPI document (`packages/api-client/openapi.json`) exported by `python -m app.export_openapi`.

The `contract-drift` CI job re-exports `openapi.json`, runs `pnpm --filter @marketly/api-client generate`, and fails if `git diff --exit-code packages/api-client` detects uncommitted changes.

## Consequences

- Contract drift is detected as a deterministic text diff on `openapi.json` and `src/schema.d.ts` with zero generated runtime code.
- `packages/api-client` stays minimal in feature `001` (types only); feature `002` adds runtime fetch wrappers (such as `openapi-fetch`) under its own approved specification/ADR.

## Alternatives Considered

- **Deferring drift checks until feature 002**: leaves MR-AC5 untestable in feature `001`.
- **orval or openapi-generator**: generates heavier runtime client code, increasing noise in diffs and complicating drift detection.

## Amendment (2026-12-12)

- **Feature**: `002-api-contract-conventions` (Research R14)
- **Additions**:
  - Adopt **`openapi-fetch` `0.17.0`** (pinned in `packages/api-client/package.json`) to implement `createApiClient(baseUrl, getAccessToken)` in `packages/api-client/src/index.ts`, adding `Authorization: Bearer` headers and per-request `X-Request-ID` UUIDs on top of the generated `schema.d.ts` types.
  - Adopt **`python-multipart` `0.0.34`** (pinned in `apps/api/pyproject.toml`), FastAPI's required runtime dependency for parsing `multipart/form-data` requests (used by `PUT /api/v1/brand-kits/{brand_kit_id}/logos/{logo_kind}`).
