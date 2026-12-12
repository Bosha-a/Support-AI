# API Changelog

All notable changes to the Marketly El Posts v1 API contract (`packages/api-client/openapi.json`) are recorded here.

See [API Conventions](api/conventions.md) and [v1 Endpoint Catalog](api/endpoint-catalog.md) for the canonical v1 contract reference.

## Entry Format

Each release or contract change adds a date section (`## YYYY-MM-DD`) with bullets categorized by kind (`added`, `changed`, `breaking`, `deprecated`, or `removed`), naming the affected operations (`METHOD /api/v1/...`). Entries marked `breaking` must state what clients must change.

CI enforces that any pull request modifying `packages/api-client/openapi.json` also updates this file.

## 2026-12-12

- **added**: v1 contract frozen — published typed stubs for the 22 new operations alongside `GET /api/v1/health`:
  - `GET /api/v1/health/ready`
  - `GET /api/v1/me`
  - `GET /api/v1/credentials`
  - `PUT /api/v1/credentials/{provider}`
  - `POST /api/v1/credentials/{provider}/verify`
  - `DELETE /api/v1/credentials/{provider}`
  - `GET /api/v1/models`
  - `GET /api/v1/brand-kits`
  - `POST /api/v1/brand-kits`
  - `GET /api/v1/brand-kits/{brand_kit_id}`
  - `PATCH /api/v1/brand-kits/{brand_kit_id}`
  - `DELETE /api/v1/brand-kits/{brand_kit_id}`
  - `PUT /api/v1/brand-kits/{brand_kit_id}/logos/{logo_kind}`
  - `DELETE /api/v1/brand-kits/{brand_kit_id}/logos/{logo_kind}`
  - `POST /api/v1/generations`
  - `GET /api/v1/generations/{generation_id}`
  - `POST /api/v1/generations/{generation_id}/cancel`
  - `GET /api/v1/content`
  - `GET /api/v1/content/{content_id}`
  - `PATCH /api/v1/content/{content_id}`
  - `DELETE /api/v1/content/{content_id}`
  - `POST /api/v1/content/{content_id}/regenerate`
