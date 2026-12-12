"""Unit tests for the API changelog CI check (US1-AC3, FR-003)."""

from __future__ import annotations

from check_api_changelog import evaluate_changelog_requirement


def test_passes_when_openapi_json_unchanged_us1_ac3() -> None:
    """US1-AC3, FR-003: Unrelated changes pass without touching docs/api-changelog.md."""
    ok, message = evaluate_changelog_requirement(
        ["apps/api/app/routers/health.py", "README.md"]
    )
    assert ok is True
    assert message == "OpenAPI contract unchanged."


def test_passes_when_both_openapi_and_changelog_changed_us1_ac3() -> None:
    """US1-AC3, FR-003: Contract changes pass when docs/api-changelog.md also changed."""
    ok, _ = evaluate_changelog_requirement(
        [
            "packages/api-client/openapi.json",
            "packages/api-client/src/schema.d.ts",
            "docs/api-changelog.md",
        ]
    )
    assert ok is True


def test_fails_when_only_contract_changed_us1_ac3() -> None:
    """US1-AC3, FR-003: Contract changes without docs/api-changelog.md fail."""
    ok, message = evaluate_changelog_requirement(
        ["packages/api-client/openapi.json", "packages/api-client/src/schema.d.ts"]
    )
    assert ok is False
    assert "docs/api-changelog.md" in message
