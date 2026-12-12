# Marketly El Posts Constitution (Pointer Copy)

> **Canonical Source**: [.specify/memory/constitution.md](../.specify/memory/constitution.md) is the canonical version of the Marketly El Posts Constitution. Any edits MUST keep both files synchronized and follow the Governance amendment process.

---

# Marketly El Posts Constitution

## Core Principles

### I. Architecture and Technology Standards

- The frontend MUST use Next.js with TypeScript, on a major version that still receives
  security fixes (currently 15.x). The exact version MUST be pinned, and moving to another
  major version MUST be documented in an ADR.
- The backend MUST use Python and FastAPI.
- Supabase MUST be used for authentication, the PostgreSQL database, Vault, and file storage.
- The codebase MUST follow a monorepo architecture.
- Frontend and backend MUST remain independently deployable.
- Frontend hosting MUST use Vercel; backend hosting MUST use Railway.
- Any technology change MUST be documented and approved before implementation.

**Rationale**: A fixed, documented stack keeps specifications, plans, and AI agents aligned and
prevents architecture drift across independently built features.

### II. Security and Data Privacy

- Security MUST be addressed in every feature from the design stage.
- Every protected backend endpoint MUST validate the Supabase JWT.
- The backend MUST derive the authenticated user's identity only from verified token claims,
  never from client-supplied identifiers.
- User-owned data MUST be isolated by backend authorization checks AND PostgreSQL Row Level
  Security; cross-user data access MUST be impossible.
- API keys MUST be stored in Supabase Vault, never as plaintext in ordinary database tables.
- Raw API keys MUST NOT be returned to the frontend, written to logs, or sent to analytics.
- Supabase service-role credentials and other privileged secrets MUST remain server-side.
- File storage MUST use private access policies unless a specific asset is intentionally public.
- Security-sensitive changes MUST include tests that exercise the security behavior.

**Rationale**: Marketly El Posts holds users' provider credentials and brand assets; a single leak or
cross-tenant read destroys trust in a BYOK product.

### III. Multi-Tenancy and Ownership

- Marketly El Posts MUST operate as a multi-tenant SaaS application.
- Each account MUST access only its own Brand Kits, assets, credentials, generations, outputs,
  and usage records.
- Ownership MUST be enforced by both the backend and database policies.
- The frontend MUST NOT be treated as a security boundary.
- Administrative or privileged access MUST be explicitly designed and documented, never
  implicitly granted.

**Rationale**: Defense in depth (API checks plus RLS) ensures that one missed check does not
expose another tenant's data.

### IV. BYOK and AI Provider Integration

- Users MUST supply their own AI provider API keys; credentials MUST be isolated per account.
- Marketly El Posts MUST NOT charge users for AI provider usage or operate a platform-funded AI billing
  model.
- Initially supported providers are Google Gemini and OpenAI.
- Provider integrations MUST be implemented as modular adapters behind a common interface;
  provider-specific logic MUST NOT be scattered through the application.
- Supported models and capabilities MUST be validated against official provider documentation
  and practical tests before being offered.
- The selected provider and model MUST be clearly shown to the user.
- The application MUST NOT silently switch providers or models; any switch MUST require
  explicit user confirmation.
- Provider errors, unsupported capabilities, and usage limits MUST be communicated clearly.

**Rationale**: Users pay their providers directly, so they must stay in control of which
provider and model consume their quota; adapters keep adding providers cheap and safe.

### V. Product and User Experience

- The primary product objective is efficient generation of social media content.
- Initially supported platforms are Facebook, Instagram, and LinkedIn.
- The core generation flow MUST produce captions and images.
- Accounts MUST be able to hold multiple Brand Kits.
- Users MUST explicitly select the Brand Kit applied to each generation; the application MUST
  NOT choose one silently.
- Generation MUST communicate progress, success, and failure states.
- The interface MUST be responsive, accessible, and consistent.
- Users MUST retain control over generated content and the supported result actions.

**Rationale**: Explicit choices (Brand Kit, provider, model) and visible state make outputs
predictable and keep users in control of their brand.

### VI. API and Integration Standards

- FastAPI's OpenAPI documentation is the initial source of truth for backend API contracts.
- Frontend and backend MUST agree on request and response schemas, authentication, validation,
  and error handling.
- API contracts MUST be documented before dependent frontend and backend work proceeds in
  parallel.
- Endpoints MUST be versioned, starting with `/api/v1`.
- Responses and errors MUST follow one consistent convention across the API.
- Breaking API changes MUST be communicated and reflected in all dependent specifications.

**Rationale**: Contract-first APIs let frontend and backend be built independently without
integration surprises.

### VII. Code Quality and Maintainability

- Code MUST be modular, readable, and maintainable.
- Business logic MUST be separated from API routing and presentation logic.
- Shared functionality MUST NOT be duplicated without a documented reason.
- Environment-specific configuration MUST come from environment variables and secure secret
  management.
- Dependencies MUST be declared, pinned, and version-controlled.
- Python code MUST use type hints wherever practical; frontend code MUST use appropriate
  TypeScript types.
- Temporary workarounds MUST be documented and tracked.

**Rationale**: Clear layering and typing keep the codebase changeable by both humans and AI
coding agents.

### VIII. Testing and Quality Assurance

- Every feature MUST have acceptance criteria before implementation begins.
- Critical business logic MUST have automated tests.
- Authentication and tenant isolation MUST have dedicated tests.
- Database migrations and RLS policies MUST be tested.
- Provider integrations MUST be tested for failure and invalid-credential scenarios.
- Frontend features MUST cover loading, empty, success, and error states.
- Critical user journeys MUST have end-to-end tests.
- A feature MUST NOT be considered complete merely because it works in a developer's local
  environment.

**Rationale**: The riskiest failures (data leaks, broken credentials, silent errors) are the
ones most likely to slip past manual local checks.

### IX. Specification-Driven Development

- Every major feature MUST have its own specification.
- Specifications MUST be small enough to review and implement independently.
- Each specification MUST identify its dependencies, acceptance criteria, and affected
  components.
- Database, backend, and frontend specifications MUST remain mutually consistent.

**Rationale**: Small, explicit specifications make parallel and agent-driven implementation
reviewable and traceable.

## Deployment and Environments

- Development, staging, and production environments MUST be separated where practical.
- Production secrets MUST NOT be committed to the repository.
- Database changes MUST be delivered through version-controlled migrations.
- Deployments MUST include health checks and appropriate monitoring.
- Rollback and recovery procedures MUST be documented for production-impacting changes.
- Production releases MUST pass the agreed acceptance and security checks.

## Definition of Done

A feature is complete only when:

- Its approved requirements are implemented.
- Its acceptance criteria are satisfied.
- Relevant automated tests pass.
- Authorization and ownership checks are verified.
- No secrets or sensitive information are exposed.
- Documentation and API contracts are updated.
- Known limitations and deviations are documented.
- The implementation is reviewed and ready for integration.

## Governance

This Constitution is the highest-level engineering governance document for Marketly El Posts. All
specifications, implementation plans, tasks, code changes, and AI coding-agent instructions
MUST comply with it.

- **Conflicts**: Where a specification conflicts with this Constitution, the conflict MUST be
  resolved before implementation.
- **Deviations**: Any deviation MUST be documented with its justification in the affected
  specification or plan.
- **AI agents**: AI coding agents MUST read and follow this Constitution before implementing
  project work. No implementation agent may independently redefine the architecture or
  security model.
- **Amendments**: Changes MUST be explicit, reviewed, approved by the project owner, and
  committed to version control with a summary of what changed and why.
- **Versioning**: The Constitution uses semantic versioning. MAJOR for removing or redefining a
  principle in a backward-incompatible way; MINOR for adding a principle or section or
  materially expanding guidance; PATCH for clarifications and wording fixes.
- **Compliance review**: Every plan MUST pass a Constitution check before design, and every
  review MUST verify compliance with the principles and the Definition of Done.

**Version**: 1.1.0 | **Ratified**: 2026-12-11 | **Last Amended**: 2026-12-12
