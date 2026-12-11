# Runbook: GitHub Branch Protection & Repository Hardening

This runbook documents the required GitHub settings for the public Marketly El Posts repository (`FR-009`, `FR-014`). Automated compliance is checked weekly and on demand by `.github/workflows/repo-settings.yml` (`scripts/ci/verify_repo_settings.py`).

## 1. `main` Branch Ruleset

Create an active Repository Ruleset targeting `~DEFAULT_BRANCH` (`main`) with **no bypass actors**:

- **Restrict creations / Restrict updates / Restrict deletions**: Block deletion and non-fast-forward (force) pushes.
- **Require linear history**: Enabled.
- **Require a pull request before merging**:
  - Required approvals: `0` (enforced instead by `ai-review` and `owner-signoff` so a solo owner can merge).
- **Require status checks to pass**:
  - Require branches to be up to date before merging (`strict_required_status_checks_policy: true`).
  - Required checks (exact context names):
    1. `ci-ok`
    2. `ai-review`
    3. `owner-signoff`

## 2. Repository Security Settings

Under **Settings → Code security and analysis**:

- **Dependency graph** & **Dependabot alerts**: Enabled.
- **Dependabot security updates**: Configured via `.github/dependabot.yml`.
- **Secret scanning**: Enabled.
- **Push protection**: Enabled.
- **Private vulnerability reporting**: Enabled.

## 3. Actions & Fork Hardening

Under **Settings → Actions → General**:

- **Fork pull request workflows from outside collaborators**: **Require approval for all outside collaborators** (`all_external_contributors`).
- **Workflow permissions**: **Read repository contents and packages permissions** (`read`).

## 4. Required Repository Labels

Create these two labels under **Issues → Labels**:

- `owner-signoff` — Applied by an owner listed in `.github/owners.txt` to approve protected-path pull requests after the latest push.
- `safe-to-review` — Applied by an owner to authorize read-only `ai-review` execution on a fork pull request.

## 5. Settings Verification Token

The weekly verifier needs to read settings that the built-in `GITHUB_TOKEN` cannot see.
Create a **fine-grained personal access token** limited to this repository, read-only:

- **Administration**: Read (rulesets, Actions permission settings)
- **Secrets**: Read (Actions secret names only; values are never readable)
- **Dependabot secrets**: Read (names only)
- **Environments**: Read
- **Metadata**: Read (granted automatically)

Store it as the Actions repository secret `REPO_SETTINGS_TOKEN`. Give it an expiry and
rotate it before it lapses; an expired or missing token fails the verifier.

## 6. Verification

Run `.github/workflows/repo-settings.yml` (`workflow_dispatch`) or locally:

```powershell
uv run --project scripts/ci python scripts/ci/verify_repo_settings.py --repo <owner>/<repo>
```
