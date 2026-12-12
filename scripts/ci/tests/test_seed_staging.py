from __future__ import annotations

import pytest

from seed_staging import SYNTHETIC_ACCOUNTS, SyntheticUserClient, seed_staging_accounts


class FakeAdminClient(SyntheticUserClient):
    def __init__(self) -> None:
        self.created: list[dict[str, object]] = []

    def create_confirmed_user(self, *, email: str, password: str) -> None:
        self.created.append(
            {
                "email": email,
                "password": password,
                "email_confirm": True,
            }
        )


def test_seed_refuses_non_staging_environments() -> None:
    client = FakeAdminClient()
    for env in ("development", "production", ""):
        with pytest.raises(RuntimeError, match="staging"):
            seed_staging_accounts(environment=env, client=client)
    assert client.created == []


def test_seed_creates_only_invalid_domain_confirmed_accounts() -> None:
    client = FakeAdminClient()
    created_emails = seed_staging_accounts(environment="staging", client=client)

    assert len(created_emails) == len(SYNTHETIC_ACCOUNTS)
    assert len(created_emails) >= 1
    assert all(email.endswith("@test.marketly.invalid") for email in created_emails)
    assert all(item["email_confirm"] is True for item in client.created)
