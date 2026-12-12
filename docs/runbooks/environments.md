# Runbook: Environments & Secret Inventory

Marketly El Posts maintains three isolated environments (`development`, `staging`, `production`). No secret values, personal data, or internal hostnames are recorded in this document (`FR-008`, `FR-013`, `FR-014`).

## Environment Matrix

| Field | `development` | `staging` | `production` |
| --- | --- | --- | --- |
| `database_project` | Local Supabase CLI stack | `marketly-supabase-staging` | `marketly-supabase-production` |
| `api_service` | Local Uvicorn (`127.0.0.1:8000`) | `marketly-api-staging` (Railway) | `marketly-api-production` (Railway) |
| `web_environment` | Local `next dev` (`localhost:3000`) | Vercel Preview & Staging | Vercel Production |
| `data_policy` | `synthetic` | `synthetic` | `real` |
| `public_signup` | N/A (local `seed.sql` user) | `false` (sign-up disabled) | `true` |
| `deploy_branch` | Any local branch | `main` only | `main` only |

**Invariants**:
- No production data is ever copied to `staging` or `development`.
- No secret value is shared across environments.
- Staging uses only synthetic accounts (`*@test.marketly.invalid`) and project-owned test provider keys.

## Secret Inventory (Names Only)

### Repository-Level CI Governance Secrets

| Secret Name | Scope | Purpose |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | GitHub **Actions** repository secret | Read-only Claude AI code review (`ai-review.yml`) |
| `ANTHROPIC_API_KEY` | GitHub **Dependabot** repository secret | Enables `ai-review.yml` on weekly Dependabot PRs |
| `REPO_SETTINGS_TOKEN` | GitHub **Actions** repository secret | Read-only fine-grained token for the weekly settings verifier (`repo-settings.yml`) |

### `staging` GitHub Environment Secrets (`main` branch only)

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `DATABASE_URL`
- `SUPABASE_JWT_SECRET`
- `RAILWAY_TOKEN`
- `VERCEL_TOKEN`
- `TEST_OPENAI_API_KEY`
- `TEST_GEMINI_API_KEY`
- `STAGING_SEED_PASSWORD` (shared password of the synthetic test accounts, so testers can sign in)

### `production` GitHub Environment Secrets (`main` branch only, owner required reviewer)

- `SUPABASE_URL`
- `SUPABASE_ANON_KEY`
- `SUPABASE_SERVICE_ROLE_KEY`
- `DATABASE_URL`
- `SUPABASE_JWT_SECRET`
- `RAILWAY_TOKEN`
- `VERCEL_TOKEN`
- `SENTRY_DSN`

## Setup Procedure

### 1. GitHub Environments

1. Create `staging` Environment with deployment branch policy restricted to `main`.
2. Create `production` Environment with deployment branch policy restricted to `main` and the repository owner added as a **required reviewer**.
3. Store environment-scoped secrets in their respective GitHub Environments (never as repository-level secrets).
4. Store `ANTHROPIC_API_KEY` in both **Actions secrets** and **Dependabot secrets**.

### 2. Supabase Projects (`staging` & `production`)

1. Create two separate Supabase projects (`marketly-supabase-staging` and `marketly-supabase-production`).
2. On **staging**, disable **Allow new users to sign up** in **Authentication → Providers / Sign In**.
3. Seed synthetic staging accounts using `.github/workflows/seed-staging.yml` (`workflow_dispatch`, `staging` environment).

### 3. Railway & Vercel

1. Create separate Railway services (`marketly-api-staging`, `marketly-api-production`) with isolated environment variables.
2. Bind Vercel Preview and Staging deployments to the staging Railway API and staging Supabase project; bind Vercel Production to production services.


### 4. Hosted Auth Settings (Once Per Project)

Configure the following in **Authentication** for both `marketly-supabase-staging` and `marketly-supabase-production`:

1. Enable **Confirm email** (`enable_confirmations = true`) and set **Minimum password length** to `8`.
2. Set **Site URL** and **Redirect URLs** to that environment's Vercel domain (`https://<domain>/**`).
3. Paste both email templates from `supabase/templates/confirmation.html` and `supabase/templates/recovery.html` into the Auth email template editor.
4. Verify that JWT signing keys are asymmetric (`ES256` or `RS256` in `GET <SUPABASE_URL>/auth/v1/.well-known/jwks.json`), and record the signing mode per environment in `docs/adr/0010-auth-signing-and-session.md`.
