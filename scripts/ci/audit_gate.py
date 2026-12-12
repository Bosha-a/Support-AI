"""Dependency audit gate combining pnpm audit, pip-audit, and time-limited exceptions."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

import yaml
from jsonschema import Draft202012Validator, FormatChecker

BLOCKING_SEVERITIES = {"high", "critical"}
MAX_EXCEPTION_DAYS = 90


@dataclass(frozen=True)
class AuditFinding:
    """Normalized vulnerability finding from npm or pip audit output."""

    id: str
    package: str
    ecosystem: Literal["npm", "pip"]
    severity: str
    title: str = ""


class AuditInputError(ValueError):
    """Raised when an audit tool's output is missing or is not a valid audit report.

    The gate fails closed: an audit that did not run is never treated as a clean audit.
    """


@dataclass
class AuditDecision:
    """Result of evaluating findings against audit-exceptions.yml."""

    passed: bool
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def load_owners(owners_path: Path) -> set[str]:
    """Load GitHub handles from .github/owners.txt."""
    if not owners_path.exists():
        return set()
    handles: set[str] = set()
    for line in owners_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            handles.add(stripped)
    return handles


def parse_pnpm_audit(raw_text: str) -> list[AuditFinding]:
    """Parse `pnpm audit --json` output into normalized findings.

    Raises AuditInputError when the output is empty, is not JSON, reports an error,
    or has no `advisories` object (for example after a registry or network failure).
    """
    if not raw_text.strip():
        raise AuditInputError("pnpm audit output is empty (the audit did not run)")
    try:
        doc = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise AuditInputError(f"pnpm audit output is not valid JSON: {exc.msg}") from exc
    if not isinstance(doc, dict):
        raise AuditInputError("pnpm audit output is not a JSON object")
    if "error" in doc:
        error = doc.get("error")
        code = error.get("code") if isinstance(error, dict) else error
        raise AuditInputError(f"pnpm audit reported an error: {code}")
    advisories = doc.get("advisories")
    if not isinstance(advisories, dict):
        raise AuditInputError("pnpm audit output has no 'advisories' object")

    findings: list[AuditFinding] = []
    for adv in advisories.values():
        if not isinstance(adv, dict):
            continue
        ghsa = str(adv.get("github_advisory_id") or adv.get("id") or "")
        cves = adv.get("cves")
        if not ghsa and isinstance(cves, list) and cves:
            ghsa = str(cves[0])
        findings.append(
            AuditFinding(
                id=ghsa,
                package=str(adv.get("module_name") or ""),
                ecosystem="npm",
                severity=str(adv.get("severity") or "").lower(),
                title=str(adv.get("title") or ""),
            )
        )
    return findings


def parse_pip_audit(raw_text: str) -> list[AuditFinding]:
    """Parse `pip-audit -f json` output into normalized findings."""
    findings: list[AuditFinding] = []
    if not raw_text.strip():
        raise AuditInputError("pip-audit output is empty (the audit did not run)")
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise AuditInputError(f"pip-audit output is not valid JSON: {exc.msg}") from exc
    deps = parsed.get("dependencies") if isinstance(parsed, dict) else None
    if not isinstance(deps, list):
        raise AuditInputError("pip-audit output has no 'dependencies' list")

    for dep in deps:
        if not isinstance(dep, dict):
            continue
        pkg_name = str(dep.get("name") or "")
        vulns = dep.get("vulns") or []
        if not isinstance(vulns, list):
            continue
        for vuln in vulns:
            if not isinstance(vuln, dict):
                continue
            vuln_id = str(vuln.get("id") or "")
            # pip-audit reports no severity. Unknown severity is treated as blocking
            # (fail closed); record a time-limited exception for a false positive.
            severity = str(vuln.get("severity") or "high").lower()
            findings.append(
                AuditFinding(
                    id=vuln_id,
                    package=pkg_name,
                    ecosystem="pip",
                    severity=severity,
                    title=str(vuln.get("description") or "")[:120],
                )
            )
    return findings


def _validate_exceptions_file(
    exceptions_path: Path,
    owners_path: Path,
    schema_path: Path,
    today: date,
) -> tuple[dict[tuple[str, str, str], dict[str, object]], list[str]]:
    errors: list[str] = []
    valid_map: dict[tuple[str, str, str], dict[str, object]] = {}

    if not exceptions_path.exists():
        return valid_map, [f"Missing audit exceptions file: {exceptions_path}"]

    data = yaml.safe_load(exceptions_path.read_text(encoding="utf-8"))
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for schema_err in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
        errors.append(f"audit-exceptions.yml schema violation: {schema_err.message}")

    if errors or not isinstance(data, dict):
        return valid_map, errors

    owners = load_owners(owners_path)
    entries = data.get("exceptions") or []
    seen_ids: set[str] = set()

    for entry in entries:
        exc_id = str(entry["id"])
        pkg = str(entry["package"])
        eco = str(entry["ecosystem"])
        added_by = str(entry["added_by"])
        added_raw = entry["added"]
        expires_raw = entry["expires"]
        added_dt = added_raw if isinstance(added_raw, date) else date.fromisoformat(str(added_raw))
        expires_dt = (
            expires_raw if isinstance(expires_raw, date) else date.fromisoformat(str(expires_raw))
        )

        if exc_id in seen_ids:
            errors.append(f"Duplicate exception id: {exc_id}")
        seen_ids.add(exc_id)

        if added_by not in owners:
            errors.append(f"Exception {exc_id}: added_by '{added_by}' is not listed in owners.txt")

        if expires_dt > added_dt + timedelta(days=MAX_EXCEPTION_DAYS):
            errors.append(
                f"Exception {exc_id}: expires ({expires_dt}) is more than 90 days after added ({added_dt})"
            )

        if expires_dt < today:
            errors.append(
                f"Expired exception: {exc_id} for {eco}/{pkg} expired on {expires_dt}"
            )
            continue

        valid_map[(exc_id, pkg, eco)] = entry

    return valid_map, errors


def evaluate_audit(
    *,
    findings: list[AuditFinding],
    exceptions_path: Path,
    owners_path: Path,
    schema_path: Path,
    today: date | None = None,
) -> AuditDecision:
    """Evaluate audit findings against schema-validated exceptions."""
    effective_today = today or date.today()
    exceptions_map, errors = _validate_exceptions_file(
        exceptions_path=exceptions_path,
        owners_path=owners_path,
        schema_path=schema_path,
        today=effective_today,
    )
    warnings: list[str] = []

    for finding in findings:
        sev = finding.severity.lower()
        if sev not in BLOCKING_SEVERITIES:
            warnings.append(
                f"[{sev or 'info'}] {finding.ecosystem}/{finding.package} ({finding.id}): {finding.title}"
            )
            continue

        key = (finding.id, finding.package, finding.ecosystem)
        if key in exceptions_map:
            continue
        errors.append(
            f"Unexcepted {sev} vulnerability: {finding.id} in {finding.ecosystem}/{finding.package}"
        )

    return AuditDecision(passed=len(errors) == 0, errors=errors, warnings=warnings)


def load_findings(pnpm_audit: Path, pip_audits: list[Path]) -> list[AuditFinding]:
    """Read every audit report; raise AuditInputError if any is missing or invalid."""
    findings: list[AuditFinding] = []
    if not pnpm_audit.is_file():
        raise AuditInputError(f"pnpm audit output not found: {pnpm_audit}")
    findings.extend(parse_pnpm_audit(pnpm_audit.read_text(encoding="utf-8")))
    for pip_path in pip_audits:
        if not pip_path.is_file():
            raise AuditInputError(f"pip-audit output not found: {pip_path}")
        findings.extend(parse_pip_audit(pip_path.read_text(encoding="utf-8")))
    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate pnpm and pip-audit JSON outputs.")
    parser.add_argument(
        "--pnpm-audit", type=Path, required=True, help="Path to pnpm audit --json output"
    )
    parser.add_argument(
        "--pip-audit", type=Path, nargs="+", required=True, help="Paths to pip-audit JSON files"
    )
    parser.add_argument(
        "--exceptions",
        type=Path,
        default=Path(".github/audit-exceptions.yml"),
    )
    parser.add_argument("--owners", type=Path, default=Path(".github/owners.txt"))
    parser.add_argument(
        "--schema",
        type=Path,
        default=Path(".github/audit-exceptions.schema.json"),
    )
    args = parser.parse_args(argv)

    try:
        findings = load_findings(args.pnpm_audit, args.pip_audit)
    except AuditInputError as exc:
        print(f"AUDIT ERROR: {exc}", file=sys.stderr)
        print("AUDIT ERROR: failing closed because an audit did not produce a report.", file=sys.stderr)
        return 1

    decision = evaluate_audit(
        findings=findings,
        exceptions_path=args.exceptions,
        owners_path=args.owners,
        schema_path=args.schema,
    )

    for warning in decision.warnings:
        print(f"AUDIT NOTE: {warning}")
    for err in decision.errors:
        print(f"AUDIT ERROR: {err}", file=sys.stderr)

    if not decision.passed:
        return 1
    print(f"Audit gate passed ({len(findings)} finding(s) evaluated).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
