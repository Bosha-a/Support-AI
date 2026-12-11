# Security Policy

## Supported Versions

Security fixes apply to the latest code on the `main` branch.

| Version / Branch | Supported |
| --- | --- |
| `main` | Yes |
| Feature branches / older commits | No |

## Reporting a Vulnerability

**Do not open a public GitHub issue for security vulnerabilities.**

Please report suspected security vulnerabilities privately using **GitHub Private Vulnerability Reporting** (Security Advisories) on this repository:

1. Navigate to the repository's **Security** tab on GitHub.
2. Select **Advisories** → **Report a vulnerability**.
3. Provide a clear description, affected paths or endpoints, reproduction steps, and potential impact.

You can expect an initial acknowledgment within 72 hours and updates as the issue is investigated and remediated.

## Secret Leak Policy

Because this repository is public, any secret, API key, token, or credential committed to Git history—even on a feature branch or immediately amended—must be treated as **compromised**:

1. **Rotate or revoke the credential immediately** at its provider before attempting any history cleanup.
2. Audit provider and platform logs for unauthorized usage.
3. Follow the internal remediation steps in [docs/runbooks/secret-leak.md](docs/runbooks/secret-leak.md).
