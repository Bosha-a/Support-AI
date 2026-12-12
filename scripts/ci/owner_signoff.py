"""Owner sign-off gate for protected repository paths."""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal, Protocol

import httpx

SIGNOFF_LABEL = "owner-signoff"
STATUS_CONTEXT = "owner-signoff"
MAX_STATUS_DESC = 140
# GitHub's "list pull request files" endpoint returns at most 3000 files. A pull request at
# that limit may hide protected files, so it cannot be verified and fails closed.
MAX_LISTED_PR_FILES = 3000
# Statuses this workflow posts come from the Actions token. Only those anchor a revision.
STATUS_CREATOR = "github-actions[bot]"


class TooManyFilesError(RuntimeError):
    """Raised when the pull request has more files than the API can list."""


def _truncate_description(text: str) -> str:
    if len(text) <= MAX_STATUS_DESC:
        return text
    return text[: MAX_STATUS_DESC - 3] + "..."


def _glob_to_regex(pattern: str) -> re.Pattern[str]:
    norm = pattern.strip().lstrip("/")
    i = 0
    out = ["^"]
    while i < len(norm):
        if norm[i : i + 3] == "**/":
            out.append("(?:.+/)?")
            i += 3
        elif norm[i : i + 2] == "**":
            out.append(".*")
            i += 2
        elif norm[i] == "*":
            out.append("[^/]*")
            i += 1
        elif norm[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(norm[i]))
            i += 1
    out.append("$")
    return re.compile("".join(out))


def load_protected_globs(path: Path) -> list[str]:
    """Load non-empty, non-comment globs from .github/owner-protected-paths.txt."""
    globs: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            globs.append(stripped)
    return globs


def load_owners(path: Path) -> set[str]:
    """Load GitHub handles from .github/owners.txt."""
    owners: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            owners.add(stripped.lower())
    return owners


def find_protected_files(changed_files: list[str], protected_globs: list[str]) -> list[str]:
    """Return changed file paths matching any protected glob."""
    patterns = [_glob_to_regex(glob) for glob in protected_globs]
    matched: list[str] = []
    for file_path in changed_files:
        posix = file_path.replace("\\", "/")
        if posix.startswith("./"):
            posix = posix[2:]
        if any(pat.match(posix) for pat in patterns):
            matched.append(posix)
    return matched


@dataclass(frozen=True)
class SignoffDecision:
    """Outcome of the owner-signoff check."""

    state: Literal["success", "failure"]
    description: str


class SignoffClient(Protocol):
    """GitHub API operations required by owner sign-off evaluation."""

    def list_pr_files(self, pr_number: int) -> list[str]: ...

    def list_pr_labels(self, pr_number: int) -> list[str]: ...

    def list_pr_timeline(self, pr_number: int) -> list[dict[str, object]]: ...

    def remove_pr_label(self, pr_number: int, label: str) -> None: ...

    def list_commit_statuses(self, sha: str) -> list[dict[str, object]]: ...

    def post_commit_status(
        self,
        sha: str,
        *,
        state: Literal["success", "failure"],
        context: str,
        description: str,
    ) -> None: ...


class GitHubRestSignoffClient:
    """Live GitHub REST API client using httpx."""

    def __init__(self, repo: str, token: str, api_url: str = "https://api.github.com") -> None:
        self.repo = repo
        self.client = httpx.Client(
            base_url=api_url.rstrip("/"),
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
            timeout=30.0,
        )

    def _get_paginated(self, path: str) -> list[dict[str, object]]:
        items: list[dict[str, object]] = []
        page = 1
        while True:
            resp = self.client.get(path, params={"per_page": 100, "page": page})
            resp.raise_for_status()
            batch = resp.json()
            if not isinstance(batch, list) or not batch:
                break
            items.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        return items

    def list_pr_files(self, pr_number: int) -> list[str]:
        """Return every path the pull request touches, including the old path of a rename.

        A file moved out of a protected folder changes that folder, so the old path counts.
        """
        rows = self._get_paginated(f"/repos/{self.repo}/pulls/{pr_number}/files")
        if len(rows) >= MAX_LISTED_PR_FILES:
            raise TooManyFilesError(f"pull request lists {len(rows)} files")
        paths: list[str] = []
        for row in rows:
            for key in ("filename", "previous_filename"):
                value = row.get(key)
                if value:
                    paths.append(str(value))
        return paths

    def list_pr_labels(self, pr_number: int) -> list[str]:
        resp = self.client.get(f"/repos/{self.repo}/issues/{pr_number}/labels")
        resp.raise_for_status()
        rows = resp.json()
        return [str(row["name"]) for row in rows if isinstance(row, dict) and "name" in row]

    def list_pr_timeline(self, pr_number: int) -> list[dict[str, object]]:
        return self._get_paginated(f"/repos/{self.repo}/issues/{pr_number}/timeline")

    def remove_pr_label(self, pr_number: int, label: str) -> None:
        resp = self.client.delete(f"/repos/{self.repo}/issues/{pr_number}/labels/{label}")
        if resp.status_code not in {200, 204, 404}:
            resp.raise_for_status()

    def list_commit_statuses(self, sha: str) -> list[dict[str, object]]:
        return self._get_paginated(f"/repos/{self.repo}/commits/{sha}/statuses")

    def post_commit_status(
        self,
        sha: str,
        *,
        state: Literal["success", "failure"],
        context: str,
        description: str,
    ) -> None:
        resp = self.client.post(
            f"/repos/{self.repo}/statuses/{sha}",
            json={
                "state": state,
                "context": context,
                "description": _truncate_description(description),
            },
        )
        resp.raise_for_status()


def _latest_signoff_label_event(
    timeline_events: list[dict[str, object]],
) -> tuple[str, str] | None:
    latest: tuple[str, str] | None = None
    for event in timeline_events:
        if event.get("event") != "labeled":
            continue
        label_obj = event.get("label")
        if not isinstance(label_obj, dict) or label_obj.get("name") != SIGNOFF_LABEL:
            continue
        actor_obj = event.get("actor")
        actor = str(actor_obj.get("login") or "") if isinstance(actor_obj, dict) else ""
        created_at = str(event.get("created_at") or "")
        latest = (actor, created_at)
    return latest


def _parse_time(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _revision_first_seen(statuses: list[dict[str, object]]) -> datetime | None:
    """Return when this workflow first posted a status on the revision.

    The server sets status timestamps, so unlike commit dates the author cannot choose them.
    The earliest one marks the moment the gate first saw this head SHA.
    """
    earliest: datetime | None = None
    for status in statuses:
        if status.get("context") != STATUS_CONTEXT:
            continue
        creator = status.get("creator")
        login = str(creator.get("login") or "") if isinstance(creator, dict) else ""
        if login != STATUS_CREATOR:
            continue
        created = _parse_time(str(status.get("created_at") or ""))
        if created is not None and (earliest is None or created < earliest):
            earliest = created
    return earliest


def evaluate_owner_signoff(
    *,
    client: SignoffClient,
    pr_number: int,
    head_sha: str,
    event_action: str,
    protected_globs: list[str],
    owners: set[str],
) -> SignoffDecision:
    """Evaluate owner-signoff per contracts/owner-signoff.md and post commit status."""
    normalized_owners = {handle.lower() for handle in owners}
    try:
        changed_files = client.list_pr_files(pr_number)
    except TooManyFilesError:
        decision = SignoffDecision(
            state="failure",
            description="Too many changed files to verify protected paths; split the pull request.",
        )
        client.post_commit_status(
            head_sha,
            state=decision.state,
            context=STATUS_CONTEXT,
            description=decision.description,
        )
        return decision
    protected_hits = find_protected_files(changed_files, protected_globs)

    if not protected_hits:
        decision = SignoffDecision(state="success", description="No protected paths changed.")
        client.post_commit_status(
            head_sha,
            state=decision.state,
            context=STATUS_CONTEXT,
            description=decision.description,
        )
        return decision

    labels = client.list_pr_labels(pr_number)

    if event_action == "synchronize" and SIGNOFF_LABEL in labels:
        try:
            client.remove_pr_label(pr_number, SIGNOFF_LABEL)
            msg = "New commits after sign-off; owner must re-apply `owner-signoff`."
        except Exception:
            msg = "Failed to remove stale `owner-signoff` label on synchronize."
        decision = SignoffDecision(state="failure", description=msg)
        client.post_commit_status(
            head_sha,
            state=decision.state,
            context=STATUS_CONTEXT,
            description=decision.description,
        )
        return decision

    if SIGNOFF_LABEL not in labels:
        summary = ", ".join(protected_hits)
        desc = _truncate_description(
            f"Protected paths changed: {summary}. Owner sign-off required."
        )
        decision = SignoffDecision(state="failure", description=desc)
        client.post_commit_status(
            head_sha,
            state=decision.state,
            context=STATUS_CONTEXT,
            description=decision.description,
        )
        return decision

    timeline = client.list_pr_timeline(pr_number)
    latest = _latest_signoff_label_event(timeline)
    if latest is None or latest[0].lower() not in normalized_owners:
        try:
            client.remove_pr_label(pr_number, SIGNOFF_LABEL)
        except Exception:
            pass
        decision = SignoffDecision(
            state="failure",
            description="Label applied by non-owner.",
        )
        client.post_commit_status(
            head_sha,
            state=decision.state,
            context=STATUS_CONTEXT,
            description=decision.description,
        )
        return decision

    actor, signed_at = latest
    # Bind the approval to this revision: the owner's label must postdate the first status the
    # gate posted on head_sha. A label left over from an earlier revision (removal failed or the
    # synchronize run was cancelled) is older than that anchor and does not count.
    first_seen = _revision_first_seen(client.list_commit_statuses(head_sha))
    signed_time = _parse_time(signed_at)
    if first_seen is None or signed_time is None or signed_time <= first_seen:
        decision = SignoffDecision(
            state="failure",
            description=(
                "Sign-off predates this commit; owner must remove and re-apply `owner-signoff`."
            ),
        )
        client.post_commit_status(
            head_sha,
            state=decision.state,
            context=STATUS_CONTEXT,
            description=decision.description,
        )
        return decision

    decision = SignoffDecision(
        state="success",
        description=_truncate_description(f"Signed off by @{actor} at {signed_at}."),
    )
    client.post_commit_status(
        head_sha,
        state=decision.state,
        context=STATUS_CONTEXT,
        description=decision.description,
    )
    return decision


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate owner sign-off for a pull request.")
    parser.add_argument("--repo", required=True, help="owner/repo")
    parser.add_argument("--pr", type=int, required=True, help="Pull request number")
    parser.add_argument("--head-sha", required=True, help="Pull request head SHA")
    parser.add_argument("--action", required=True, help="pull_request_target event action")
    parser.add_argument(
        "--protected-paths",
        type=Path,
        default=Path(".github/owner-protected-paths.txt"),
    )
    parser.add_argument("--owners", type=Path, default=Path(".github/owners.txt"))
    args = parser.parse_args(argv)

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        print("Missing GITHUB_TOKEN environment variable.", file=sys.stderr)
        return 1

    client = GitHubRestSignoffClient(repo=args.repo, token=token)
    decision = evaluate_owner_signoff(
        client=client,
        pr_number=args.pr,
        head_sha=args.head_sha,
        event_action=args.action,
        protected_globs=load_protected_globs(args.protected_paths),
        owners=load_owners(args.owners),
    )
    print(f"owner-signoff: {decision.state} - {decision.description}")
    return 0 if decision.state == "success" else 1


if __name__ == "__main__":
    raise SystemExit(main())
