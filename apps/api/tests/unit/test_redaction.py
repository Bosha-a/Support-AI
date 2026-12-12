"""Tests for log redaction filter and per-request secret registry (AU-AC4, AU-R11, SC-003)."""

from __future__ import annotations

import contextvars
import logging

import pytest

from app.logging import RedactingFilter, install_redaction, redact, register_secret


@pytest.mark.parametrize(
    ("label", "secret"),
    [
        ("bearer", "Bearer eyJabc123.def456.ghi789"),
        ("bearer_lower", "bearer my-secret-token-value"),
        ("jwt", "eyJhbGciOiJFUzI1NiJ9.eyJzdWIiOiIxMjMifQ.sig"),
        # Fake keys are assembled at runtime so the literal never matches the repo's
        # gitleaks rules (secret-scan job); the joined values still match redact()'s patterns.
        ("openai", "sk-" + "proj-" + "ABCDEFGHIJKLMNOPQRST"),
        ("gemini", "AIza" + "SyA" + "1234567890" * 3 + "12"),
    ],
)
def test_static_patterns_are_redacted_au_r11_sc_003(label: str, secret: str) -> None:
    """AU-R11, SC-003: Every static secret/token pattern is replaced by [REDACTED]."""
    output = redact(f"failed {label}: {secret} end")
    assert secret not in output
    assert "[REDACTED]" in output


def test_registered_secret_is_scoped_to_current_context_au_r11() -> None:
    """AU-R11: register_secret redacts in the current context only and ignores <8 chars."""

    def _run_in_ctx() -> None:
        register_secret("short7!")
        register_secret("custom-secret-value-1234")
        assert redact("short7!") == "short7!"
        assert redact("leaked custom-secret-value-1234 here") == "leaked [REDACTED] here"

    contextvars.copy_context().run(_run_in_ctx)

    def _fresh_ctx() -> str:
        return redact("leaked custom-secret-value-1234 here")

    assert contextvars.copy_context().run(_fresh_ctx) == "leaked custom-secret-value-1234 here"


def test_redacting_filter_scrubs_exceptions_and_clears_record_fields_au_ac4() -> None:
    """AU-AC4: RedactingFilter scrubs formatted messages/exceptions and clears args/exc_info."""
    # Assembled at runtime so the literal never matches the repo's gitleaks rules.
    jwt_token = ".".join(["eyJhbGciOiJFUzI1NiJ9", "eyJzdWIiOiJ1c2VyIn0", "signature"])
    log_filter = RedactingFilter()

    try:
        raise RuntimeError(f"boom with {jwt_token}")
    except RuntimeError as exc:
        record = logging.LogRecord(
            name="test.logger",
            level=logging.ERROR,
            pathname=__file__,
            lineno=1,
            msg="auth failed for header %s",
            args=(f"Bearer {jwt_token}",),
            exc_info=(type(exc), exc, exc.__traceback__),
        )

    assert log_filter.filter(record) is True
    assert jwt_token not in str(record.msg)
    assert "[REDACTED]" in str(record.msg)
    assert record.args is None
    assert record.exc_info is None
    assert record.exc_text is None


def test_install_redaction_attaches_filter_to_uvicorn_loggers() -> None:
    """AU-R11: install_redaction attaches RedactingFilter idempotently to root and uvicorn."""
    install_redaction()
    install_redaction()

    for logger_name in ("", "uvicorn", "uvicorn.error", "uvicorn.access"):
        target = logging.getLogger(logger_name)
        filters = [f for f in target.filters if isinstance(f, RedactingFilter)]
        assert len(filters) == 1, f"expected single RedactingFilter on {logger_name or 'root'}"


def test_uvicorn_access_records_keep_their_five_args_and_are_redacted_au_r11() -> None:
    """AU-R11: uvicorn's AccessFormatter unpacks exactly five args; the filter must keep
    them (redacted) instead of collapsing the record, or every access log line breaks."""
    from uvicorn.logging import AccessFormatter

    jwt_token = ".".join(["eyJhbGciOiJFUzI1NiJ9", "eyJzdWIiOiJ1c2VyIn0", "signature"])
    record = logging.LogRecord(
        name="uvicorn.access",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg='%s - "%s %s HTTP/%s" %d',
        args=("127.0.0.1:5000", "GET", f"/api/v1/me?t={jwt_token}", "1.1", 200),
        exc_info=None,
    )

    assert RedactingFilter().filter(record) is True
    assert isinstance(record.args, tuple) and len(record.args) == 5

    line = AccessFormatter(fmt="%(client_addr)s %(request_line)s %(status_code)s").format(record)
    assert jwt_token not in line
    assert "[REDACTED]" in line
    assert "GET /api/v1/me?t=" in line
