"""Tests for shared schemas: ErrorBody, UtcDateTime, and PageParams."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import BaseModel, ValidationError

from app.schemas.common import ErrorBody, PageParams, UtcDateTime


class _TimestampModel(BaseModel):
    created_at: UtcDateTime


def test_error_body_rejects_non_dotted_code_and_long_message() -> None:
    """ErrorBody requires dotted code, 1-300 char message, and defaults details to {}."""
    rid = uuid4()
    valid = ErrorBody(code="validation.failed", message="Invalid input.", request_id=rid)
    assert valid.details == {}

    with pytest.raises(ValidationError):
        ErrorBody(code="notdotted", message="Invalid input.", request_id=rid)

    with pytest.raises(ValidationError):
        ErrorBody(code="validation.failed", message="x" * 301, request_id=rid)


def test_utc_datetime_rejects_naive_and_serializes_with_z_suffix() -> None:
    """UtcDateTime rejects naive datetimes and converts aware offsets to UTC Z."""
    with pytest.raises(ValidationError):
        _TimestampModel(created_at=datetime(2026, 12, 12, 10, 0, 0))

    with pytest.raises(ValidationError):
        _TimestampModel.model_validate({"created_at": "2026-12-12T10:00:00"})

    plus_two = timezone(timedelta(hours=2))
    model = _TimestampModel(created_at=datetime(2026, 12, 12, 12, 0, 0, tzinfo=plus_two))
    assert model.created_at.tzinfo == UTC
    assert model.created_at.hour == 10
    assert model.model_dump_json() == '{"created_at":"2026-12-12T10:00:00Z"}'


def test_page_params_defaults_and_bounds() -> None:
    """PageParams defaults limit to 20 and accepts boundary values 1 and 50."""
    default_params = PageParams()
    assert default_params.limit == 20
    assert default_params.cursor is None

    min_params = PageParams(limit=1)
    assert min_params.limit == 1

    max_params = PageParams(limit=50)
    assert max_params.limit == 50
