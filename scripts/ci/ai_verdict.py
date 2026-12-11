"""Parse the final verdict line of an AI code review comment."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Literal

EXACT_PASS_LINE = "AI-REVIEW-VERDICT: pass"


def parse_verdict(comment_text: str) -> Literal["pass", "fail"]:
    """Return 'pass' only if the final non-empty line is `AI-REVIEW-VERDICT: pass`."""
    lines = [line.strip() for line in comment_text.splitlines() if line.strip()]
    if not lines:
        return "fail"
    return "pass" if lines[-1] == EXACT_PASS_LINE else "fail"


def _load_messages(raw: str) -> list[Any]:
    """Load the action's execution log: a JSON array, or one JSON object per line."""
    raw = raw.strip()
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        messages: list[Any] = []
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                messages.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return messages
    return parsed if isinstance(parsed, list) else [parsed]


def _assistant_text(message: dict[str, Any]) -> str:
    inner = message.get("message")
    content = inner.get("content") if isinstance(inner, dict) else None
    if not isinstance(content, list):
        return ""
    parts = [
        str(block.get("text", ""))
        for block in content
        if isinstance(block, dict) and block.get("type") == "text"
    ]
    return "\n".join(part for part in parts if part)


def extract_review_text(execution_log: str) -> str:
    """Return the reviewer's final answer from the Claude Code action's execution log.

    The verdict is read only from this log, which the workflow itself produced. It is
    never read from pull request comments, which anyone can write on a public repository.
    """
    messages = [m for m in _load_messages(execution_log) if isinstance(m, dict)]
    for message in reversed(messages):
        if message.get("type") == "result" and isinstance(message.get("result"), str):
            return str(message["result"])
    for message in reversed(messages):
        if message.get("type") == "assistant":
            text = _assistant_text(message)
            if text.strip():
                return text
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Parse AI review verdict line.")
    parser.add_argument("--file", type=Path, help="Read review text from file instead of stdin.")
    parser.add_argument(
        "--execution-file",
        type=Path,
        help="Read the review from the Claude Code action's execution log (JSON).",
    )
    parser.add_argument(
        "--review-out",
        type=Path,
        help="With --execution-file, also write the extracted review text to this file.",
    )
    parser.add_argument(
        "--exit-code",
        action="store_true",
        help="Exit with code 1 when verdict is fail.",
    )
    args = parser.parse_args(argv)

    if args.execution_file:
        text = (
            extract_review_text(args.execution_file.read_text(encoding="utf-8"))
            if args.execution_file.is_file()
            else ""
        )
        if args.review_out:
            args.review_out.write_text(text, encoding="utf-8")
    elif args.file:
        text = args.file.read_text(encoding="utf-8")
    else:
        text = sys.stdin.read()
    verdict = parse_verdict(text)
    print(verdict)
    if args.exit_code and verdict != "pass":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
