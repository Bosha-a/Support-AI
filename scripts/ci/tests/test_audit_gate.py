from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from audit_gate import (
    AuditFinding,
    AuditInputError,
    evaluate_audit,
    main,
    parse_pip_audit,
    parse_pnpm_audit,
)

SCHEMA_PATH = Path(__file__).resolve().parents[3] / ".github" / "audit-exceptions.schema.json"


def _write_owners(tmp_path: Path, handles: list[str] | None = None) -> Path:
    owners = tmp_path / "owners.txt"
    owners.write_text("\n".join(handles or ["alice-owner"]) + "\n", encoding="utf-8")
    return owners


def _write_exceptions(tmp_path: Path, payload: object) -> Path:
    import yaml

    exc_file = tmp_path / "audit-exceptions.yml"
    exc_file.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return exc_file


def _high_finding(advisory_id: str = "GHSA-1234-5678-90ab") -> AuditFinding:
    return AuditFinding(
        id=advisory_id,
        package="example-pkg",
        ecosystem="npm",
        severity="high",
        title="Example high severity issue",
    )


def test_high_advisory_without_exception_fails(tmp_path: Path) -> None:
    owners = _write_owners(tmp_path)
    exc = _write_exceptions(tmp_path, {"exceptions": []})

    result = evaluate_audit(
        findings=[_high_finding()],
        exceptions_path=exc,
        owners_path=owners,
        schema_path=SCHEMA_PATH,
        today=date(2026, 12, 11),
    )

    assert not result.passed
    assert any("GHSA-1234-5678-90ab" in err for err in result.errors)


def test_matching_unexpired_exception_passes(tmp_path: Path) -> None:
    owners = _write_owners(tmp_path)
    exc = _write_exceptions(
        tmp_path,
        {
            "exceptions": [
                {
                    "id": "GHSA-1234-5678-90ab",
                    "package": "example-pkg",
                    "ecosystem": "npm",
                    "reason": "No upstream patch is available for Next 14 yet.",
                    "mitigation": "Input is validated server-side and behind auth.",
                    "added": "2026-12-01",
                    "expires": "2027-01-15",
                    "added_by": "alice-owner",
                }
            ]
        },
    )

    result = evaluate_audit(
        findings=[_high_finding()],
        exceptions_path=exc,
        owners_path=owners,
        schema_path=SCHEMA_PATH,
        today=date(2026, 12, 11),
    )

    assert result.passed
    assert result.errors == []


def test_expired_exception_fails_with_expired_message(tmp_path: Path) -> None:
    owners = _write_owners(tmp_path)
    exc = _write_exceptions(
        tmp_path,
        {
            "exceptions": [
                {
                    "id": "GHSA-1234-5678-90ab",
                    "package": "example-pkg",
                    "ecosystem": "npm",
                    "reason": "No upstream patch is available for Next 14 yet.",
                    "mitigation": "Input is validated server-side and behind auth.",
                    "added": "2026-10-01",
                    "expires": "2026-12-01",
                    "added_by": "alice-owner",
                }
            ]
        },
    )

    result = evaluate_audit(
        findings=[_high_finding()],
        exceptions_path=exc,
        owners_path=owners,
        schema_path=SCHEMA_PATH,
        today=date(2026, 12, 11),
    )

    assert not result.passed
    assert any("expired exception" in err.lower() for err in result.errors)


def test_exception_expiry_over_90_days_is_invalid(tmp_path: Path) -> None:
    owners = _write_owners(tmp_path)
    exc = _write_exceptions(
        tmp_path,
        {
            "exceptions": [
                {
                    "id": "GHSA-1234-5678-90ab",
                    "package": "example-pkg",
                    "ecosystem": "npm",
                    "reason": "No upstream patch is available for Next 14 yet.",
                    "mitigation": "Input is validated server-side and behind auth.",
                    "added": "2026-12-01",
                    "expires": "2027-03-15",
                    "added_by": "alice-owner",
                }
            ]
        },
    )

    result = evaluate_audit(
        findings=[],
        exceptions_path=exc,
        owners_path=owners,
        schema_path=SCHEMA_PATH,
        today=date(2026, 12, 11),
    )

    assert not result.passed
    assert any("90 days" in err for err in result.errors)


def test_exception_added_by_non_owner_is_invalid(tmp_path: Path) -> None:
    owners = _write_owners(tmp_path, ["alice-owner"])
    exc = _write_exceptions(
        tmp_path,
        {
            "exceptions": [
                {
                    "id": "GHSA-1234-5678-90ab",
                    "package": "example-pkg",
                    "ecosystem": "npm",
                    "reason": "No upstream patch is available for Next 14 yet.",
                    "mitigation": "Input is validated server-side and behind auth.",
                    "added": "2026-12-01",
                    "expires": "2027-01-15",
                    "added_by": "mallory",
                }
            ]
        },
    )

    result = evaluate_audit(
        findings=[],
        exceptions_path=exc,
        owners_path=owners,
        schema_path=SCHEMA_PATH,
        today=date(2026, 12, 11),
    )

    assert not result.passed
    assert any("owners.txt" in err for err in result.errors)


def test_schema_violation_fails(tmp_path: Path) -> None:
    owners = _write_owners(tmp_path)
    exc = _write_exceptions(
        tmp_path,
        {
            "exceptions": [
                {
                    "id": "NOT-A-VALID-ID",
                    "package": "example-pkg",
                    "ecosystem": "npm",
                    "reason": "short",
                    "mitigation": "none",
                    "added": "2026-12-01",
                    "expires": "2027-01-15",
                    "added_by": "alice-owner",
                }
            ]
        },
    )

    result = evaluate_audit(
        findings=[],
        exceptions_path=exc,
        owners_path=owners,
        schema_path=SCHEMA_PATH,
        today=date(2026, 12, 11),
    )

    assert not result.passed
    assert result.errors
    assert json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))["title"]


# --- Fail-closed input handling: an audit that did not run must never pass. ---

CLEAN_PNPM = json.dumps({"actions": [], "advisories": {}, "muted": [], "metadata": {}})
CLEAN_PIP = json.dumps({"dependencies": [{"name": "fastapi", "version": "1.0", "vulns": []}]})


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "not json",
        json.dumps({"error": {"code": "ERR_PNPM_AUDIT_BAD_RESPONSE"}}),
        json.dumps({"metadata": {}}),
        json.dumps([]),
    ],
)
def test_invalid_pnpm_output_raises(raw: str) -> None:
    with pytest.raises(AuditInputError):
        parse_pnpm_audit(raw)


@pytest.mark.parametrize("raw", ["", "not json", json.dumps({"fixes": []}), json.dumps([])])
def test_invalid_pip_output_raises(raw: str) -> None:
    with pytest.raises(AuditInputError):
        parse_pip_audit(raw)


def test_clean_reports_parse_to_no_findings() -> None:
    assert parse_pnpm_audit(CLEAN_PNPM) == []
    assert parse_pip_audit(CLEAN_PIP) == []


def _run_main(tmp_path: Path, pnpm_text: str | None, pip_text: str | None) -> int:
    owners = _write_owners(tmp_path)
    exc = _write_exceptions(tmp_path, {"exceptions": []})
    pnpm = tmp_path / "pnpm.json"
    pip = tmp_path / "pip.json"
    if pnpm_text is not None:
        pnpm.write_text(pnpm_text, encoding="utf-8")
    if pip_text is not None:
        pip.write_text(pip_text, encoding="utf-8")
    return main(
        [
            "--pnpm-audit", str(pnpm),
            "--pip-audit", str(pip),
            "--exceptions", str(exc),
            "--owners", str(owners),
            "--schema", str(SCHEMA_PATH),
        ]
    )


def test_main_passes_with_clean_reports(tmp_path: Path) -> None:
    assert _run_main(tmp_path, CLEAN_PNPM, CLEAN_PIP) == 0


def test_main_fails_when_pnpm_report_missing(tmp_path: Path) -> None:
    assert _run_main(tmp_path, None, CLEAN_PIP) == 1


def test_main_fails_when_pip_report_missing(tmp_path: Path) -> None:
    assert _run_main(tmp_path, CLEAN_PNPM, None) == 1


def test_main_fails_when_pnpm_reports_error(tmp_path: Path) -> None:
    error = json.dumps({"error": {"code": "ERR_PNPM_AUDIT_BAD_RESPONSE"}})
    assert _run_main(tmp_path, error, CLEAN_PIP) == 1
