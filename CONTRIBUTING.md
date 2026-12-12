# Contributing to Marketly El Posts

Thank you for contributing to Marketly El Posts. Please review [docs/constitution.md](docs/constitution.md) and the guidelines below before opening a pull request.

## Local Development (Windows Only)

Local development scripts and instructions target **Windows 11 with PowerShell** and **Docker Desktop**:

1. Check prerequisites: `pnpm dev:check`
2. Install dependencies and generate local `.env` files: `pnpm dev:setup`
3. Start Supabase, the FastAPI backend, and the Next.js web app: `pnpm dev:start`

See [README.md](README.md) for full setup and troubleshooting instructions.

## Pull Request Flow & Required Checks

Every pull request targeting `main` must pass three required checks:

1. **`ci-ok`**: Aggregates path-filtered CI jobs (`web`, `api`, `db`, `contract-drift`, `ci-scripts`, `dependency-audit`) and always-on `secret-scan`.
2. **`ai-review`**: Automated review of the diff against the Constitution and feature specifications.
   - For pull requests from **forks**, an owner must apply the `safe-to-review` label before the AI review runs with secrets. Pushing new commits to a fork removes `safe-to-review`.
3. **`owner-signoff`**: Enforced whenever a pull request modifies protected paths listed in `.github/owner-protected-paths.txt` (security modules, database migrations/tests, the Constitution, `.github/**`, and dependency manifests).
   - An owner listed in `.github/owners.txt` must apply the `owner-signoff` label after reviewing.
   - Any new push (`synchronize`) removes `owner-signoff`, requiring re-sign-off on the updated head commit.

Ordinary changes that do not touch protected paths can merge once `ci-ok`, `ai-review`, and `owner-signoff` pass.

## Architecture Decision Records (ADRs)

Per Constitution Article I.8, introducing a **new direct dependency** (in any `package.json` or `pyproject.toml`) or a **new GitHub Action** requires an **Accepted** ADR in `docs/adr/` that names it before merge (version bumps of existing dependencies are exempt).

Use [docs/adr/0000-template.md](docs/adr/0000-template.md) when proposing a new ADR.

## Security

Never commit `.env` files, API keys, tokens, or personal/internal environment details. Report vulnerabilities privately per [SECURITY.md](SECURITY.md).
