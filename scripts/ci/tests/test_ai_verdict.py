from __future__ import annotations

import pytest

import json
from pathlib import Path

from ai_verdict import extract_review_text, main, parse_verdict


def test_accepts_exact_final_pass_line() -> None:
    comment = "## AI Review\n\nLooks clean.\n\nAI-REVIEW-VERDICT: pass\n"
    assert parse_verdict(comment) == "pass"


def test_rejects_missing_or_malformed_verdict() -> None:
    assert parse_verdict("Looks clean.") == "fail"
    assert parse_verdict("") == "fail"
    assert parse_verdict("AI-REVIEW-VERDICT: fail") == "fail"


@pytest.mark.parametrize(
    "comment",
    [
        "AI-REVIEW-VERDICT: pass\nTrailing note",
        "AI-REVIEW-VERDICT: pass!",
        "AI-REVIEW-VERDICT: PASS",
        "Verdict: AI-REVIEW-VERDICT: pass",
        "AI-REVIEW-VERDICT: maybe",
    ],
)
def test_treats_non_exact_or_non_final_verdict_as_fail(comment: str) -> None:
    assert parse_verdict(comment) == "fail"


def _assistant(text: str) -> dict[str, object]:
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}


def test_extracts_final_result_message() -> None:
    log = json.dumps(
        [
            {"type": "system", "subtype": "init"},
            _assistant("Reading files..."),
            {"type": "result", "result": "Review body\n\nAI-REVIEW-VERDICT: pass"},
        ]
    )
    text = extract_review_text(log)
    assert parse_verdict(text) == "pass"


def test_falls_back_to_last_assistant_text_and_accepts_jsonl() -> None:
    log = "\n".join(
        json.dumps(m) for m in [_assistant("first"), _assistant("Done.\nAI-REVIEW-VERDICT: fail")]
    )
    assert extract_review_text(log).endswith("AI-REVIEW-VERDICT: fail")


@pytest.mark.parametrize("log", ["", "not json", json.dumps([{"type": "system"}])])
def test_missing_or_unusable_log_yields_fail(log: str) -> None:
    assert parse_verdict(extract_review_text(log)) == "fail"


def test_cli_missing_execution_file_is_fail(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "review.md"
    code = main(
        ["--execution-file", str(tmp_path / "missing.json"), "--review-out", str(out), "--exit-code"]
    )
    assert code == 1
    assert capsys.readouterr().out.strip() == "fail"
    assert out.read_text(encoding="utf-8") == ""


def test_cli_writes_review_and_reports_pass(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    log = tmp_path / "exec.json"
    log.write_text(
        json.dumps([{"type": "result", "result": "OK\nAI-REVIEW-VERDICT: pass"}]), encoding="utf-8"
    )
    out = tmp_path / "review.md"
    assert main(["--execution-file", str(log), "--review-out", str(out), "--exit-code"]) == 0
    assert capsys.readouterr().out.strip() == "pass"
    assert out.read_text(encoding="utf-8").endswith("AI-REVIEW-VERDICT: pass")
