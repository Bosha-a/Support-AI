"""Seed synthetic, pre-confirmed test accounts into the staging Supabase project."""

from __future__ import annotations

import os
import secrets
import sys
from typing import Protocol

import httpx

ALLOWED_SYNTHETIC_DOMAIN = "@test.marketly.invalid"
SYNTHETIC_ACCOUNTS = (
    "tester-1@test.marketly.invalid",
    "tester-2@test.marketly.invalid",
)


class SyntheticUserClient(Protocol):
    """Supabase Auth admin client interface for creating confirmed synthetic users."""

    def create_confirmed_user(self, *, email: str, password: str) -> None: ...


class SupabaseAdminClient:
    """Supabase GoTrue Admin API client."""

    def __init__(self, supabase_url: str, service_role_key: str) -> None:
        self.client = httpx.Client(
            base_url=supabase_url.rstrip("/"),
            headers={
                "Authorization": f"Bearer {service_role_key}",
                "apikey": service_role_key,
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    def create_confirmed_user(self, *, email: str, password: str) -> None:
        resp = self.client.post(
            "/auth/v1/admin/users",
            json={
                "email": email,
                "password": password,
                "email_confirm": True,
                "user_metadata": {"synthetic": True},
            },
        )
        # 422 is returned if the synthetic account already exists; keep seeding idempotent.
        if resp.status_code == 422:
            return
        resp.raise_for_status()


def seed_staging_accounts(
    *,
    environment: str,
    client: SyntheticUserClient,
    password: str | None = None,
) -> list[str]:
    """Create synthetic pre-confirmed accounts; refuses any non-staging environment."""
    if environment != "staging":
        raise RuntimeError(
            f"seed_staging.py refuses to run outside ENVIRONMENT=staging (got {environment!r})."
        )

    seeded: list[str] = []
    for email in SYNTHETIC_ACCOUNTS:
        if not email.endswith(ALLOWED_SYNTHETIC_DOMAIN):
            raise ValueError(f"Refusing non-synthetic email address: {email}")
        effective_password = password or secrets.token_urlsafe(24)
        client.create_confirmed_user(email=email, password=effective_password)
        seeded.append(email)
    return seeded


def main() -> int:
    environment = os.environ.get("ENVIRONMENT", "")
    supabase_url = os.environ.get("SUPABASE_URL", "")
    service_role_key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    seed_password = os.environ.get("STAGING_SEED_PASSWORD", "")

    if environment != "staging":
        print(
            f"Refusing to run staging seed when ENVIRONMENT={environment!r} (must be 'staging').",
            file=sys.stderr,
        )
        return 1

    if not supabase_url or not service_role_key:
        print("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required.", file=sys.stderr)
        return 1

    # Without a known password the seeded accounts could never be used to sign in.
    if len(seed_password) < 12:
        print(
            "STAGING_SEED_PASSWORD is required (at least 12 characters) so testers can sign in.",
            file=sys.stderr,
        )
        return 1

    client = SupabaseAdminClient(supabase_url=supabase_url, service_role_key=service_role_key)
    emails = seed_staging_accounts(environment=environment, client=client, password=seed_password)
    print(f"Seeded {len(emails)} synthetic staging account(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
