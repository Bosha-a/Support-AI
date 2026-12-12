from __future__ import annotations

from dataclasses import dataclass, field

import httpx

from owner_signoff import (
    GitHubRestSignoffClient,
    SignoffClient,
    TooManyFilesError,
    evaluate_owner_signoff,
)


@dataclass
class FakeGitHubClient(SignoffClient):
    changed_files: list[str]
    labels: list[str]
    timeline_events: list[dict[str, object]]
    removed_labels: list[str] = field(default_factory=list)
    posted_statuses: list[tuple[str, str, str, str]] = field(default_factory=list)
    remove_should_fail: bool = False
    too_many_files: bool = False
    statuses: list[dict[str, object]] = field(default_factory=list)

    def list_pr_files(self, pr_number: int) -> list[str]:
        if self.too_many_files:
            raise TooManyFilesError("3000 files")
        return list(self.changed_files)

    def list_pr_labels(self, pr_number: int) -> list[str]:
        return list(self.labels)

    def list_pr_timeline(self, pr_number: int) -> list[dict[str, object]]:
        return list(self.timeline_events)

    def remove_pr_label(self, pr_number: int, label: str) -> None:
        if self.remove_should_fail:
            raise RuntimeError("API error removing label")
        self.removed_labels.append(label)
        if label in self.labels:
            self.labels.remove(label)

    def list_commit_statuses(self, sha: str) -> list[dict[str, object]]:
        return list(self.statuses)

    def post_commit_status(
        self,
        sha: str,
        *,
        state: str,
        context: str,
        description: str,
    ) -> None:
        self.posted_statuses.append((sha, state, context, description))


PROTECTED = [
    "supabase/migrations/**",
    ".github/**",
    "apps/api/pyproject.toml",
]
OWNERS = {"alice-owner"}


def _gate_status(created_at: str, login: str = "github-actions[bot]") -> dict[str, object]:
    return {"context": "owner-signoff", "creator": {"login": login}, "created_at": created_at}


def test_no_protected_path_passes_immediately() -> None:
    client = FakeGitHubClient(
        changed_files=["README.md", "apps/web/src/app/page.tsx"],
        labels=[],
        timeline_events=[],
    )

    decision = evaluate_owner_signoff(
        client=client,
        pr_number=12,
        head_sha="deadbeef",
        event_action="opened",
        protected_globs=PROTECTED,
        owners=OWNERS,
    )

    assert decision.state == "success"
    assert decision.description == "No protected paths changed."
    assert client.posted_statuses == [
        ("deadbeef", "success", "owner-signoff", "No protected paths changed.")
    ]


def test_synchronize_with_label_removes_label_and_fails() -> None:
    client = FakeGitHubClient(
        changed_files=["supabase/migrations/20261212000000_base.sql"],
        labels=["owner-signoff"],
        timeline_events=[
            {
                "event": "labeled",
                "label": {"name": "owner-signoff"},
                "actor": {"login": "alice-owner"},
                "created_at": "2026-12-11T10:00:00Z",
            }
        ],
    )

    decision = evaluate_owner_signoff(
        client=client,
        pr_number=12,
        head_sha="cafe1234",
        event_action="synchronize",
        protected_globs=PROTECTED,
        owners=OWNERS,
    )

    assert client.removed_labels == ["owner-signoff"]
    assert decision.state == "failure"
    assert "re-apply" in decision.description
    assert len(client.posted_statuses) == 1
    assert client.posted_statuses[0][:3] == ("cafe1234", "failure", "owner-signoff")


def test_missing_label_fails() -> None:
    client = FakeGitHubClient(
        changed_files=["supabase/migrations/20261212000000_base.sql"],
        labels=[],
        timeline_events=[],
    )

    decision = evaluate_owner_signoff(
        client=client,
        pr_number=12,
        head_sha="cafe1234",
        event_action="opened",
        protected_globs=PROTECTED,
        owners=OWNERS,
    )

    assert decision.state == "failure"
    assert "Protected paths changed" in decision.description
    assert client.posted_statuses[0][:3] == ("cafe1234", "failure", "owner-signoff")


def test_label_applied_by_non_owner_is_removed_and_fails() -> None:
    client = FakeGitHubClient(
        changed_files=[".github/workflows/ci.yml"],
        labels=["owner-signoff"],
        timeline_events=[
            {
                "event": "labeled",
                "label": {"name": "owner-signoff"},
                "actor": {"login": "contributor-bob"},
                "created_at": "2026-12-11T10:00:00Z",
            }
        ],
    )

    decision = evaluate_owner_signoff(
        client=client,
        pr_number=12,
        head_sha="abcd5678",
        event_action="labeled",
        protected_globs=PROTECTED,
        owners=OWNERS,
    )

    assert client.removed_labels == ["owner-signoff"]
    assert decision.state == "failure"
    assert "non-owner" in decision.description.lower()
    assert len(client.posted_statuses) == 1
    assert client.posted_statuses[0][:3] == ("abcd5678", "failure", "owner-signoff")


def test_valid_owner_label_on_current_head_passes() -> None:
    client = FakeGitHubClient(
        changed_files=["apps/api/pyproject.toml"],
        labels=["owner-signoff"],
        timeline_events=[
            {
                "event": "labeled",
                "label": {"name": "owner-signoff"},
                "actor": {"login": "alice-owner"},
                "created_at": "2026-12-11T10:05:00Z",
            }
        ],
        statuses=[_gate_status("2026-12-11T10:01:00Z")],
    )

    decision = evaluate_owner_signoff(
        client=client,
        pr_number=12,
        head_sha="ffff0000",
        event_action="labeled",
        protected_globs=PROTECTED,
        owners=OWNERS,
    )

    assert client.removed_labels == []
    assert decision.state == "success"
    assert "Signed off by @alice-owner at 2026-12-11T10:05:00Z." == decision.description
    assert client.posted_statuses == [
        (
            "ffff0000",
            "success",
            "owner-signoff",
            "Signed off by @alice-owner at 2026-12-11T10:05:00Z.",
        )
    ]


def _owner_label(created_at: str) -> dict[str, object]:
    return {
        "event": "labeled",
        "label": {"name": "owner-signoff"},
        "actor": {"login": "alice-owner"},
        "created_at": created_at,
    }


def test_stale_label_from_earlier_revision_fails() -> None:
    # Synchronize run failed to remove the label; a later event must not accept it.
    client = FakeGitHubClient(
        changed_files=["apps/api/pyproject.toml"],
        labels=["owner-signoff"],
        timeline_events=[_owner_label("2026-12-11T10:00:00Z")],
        statuses=[_gate_status("2026-12-11T11:00:00Z")],
    )
    decision = evaluate_owner_signoff(
        client=client,
        pr_number=12,
        head_sha="newsha",
        event_action="unlabeled",
        protected_globs=PROTECTED,
        owners=OWNERS,
    )
    assert decision.state == "failure"
    assert "predates" in decision.description
    assert client.posted_statuses[-1][:2] == ("newsha", "failure")


def test_revision_never_seen_by_gate_fails_closed() -> None:
    # Synchronize run was cancelled before posting anything on the new head.
    client = FakeGitHubClient(
        changed_files=["apps/api/pyproject.toml"],
        labels=["owner-signoff"],
        timeline_events=[_owner_label("2026-12-11T10:00:00Z")],
    )
    decision = evaluate_owner_signoff(
        client=client,
        pr_number=12,
        head_sha="newsha",
        event_action="labeled",
        protected_globs=PROTECTED,
        owners=OWNERS,
    )
    assert decision.state == "failure"


def test_anchor_ignores_statuses_from_other_creators() -> None:
    client = FakeGitHubClient(
        changed_files=["apps/api/pyproject.toml"],
        labels=["owner-signoff"],
        timeline_events=[_owner_label("2026-12-11T10:05:00Z")],
        statuses=[
            _gate_status("2026-12-11T09:00:00Z", login="someone-else"),
            _gate_status("2026-12-11T10:30:00Z"),
        ],
    )
    decision = evaluate_owner_signoff(
        client=client,
        pr_number=12,
        head_sha="newsha",
        event_action="labeled",
        protected_globs=PROTECTED,
        owners=OWNERS,
    )
    assert decision.state == "failure"


def test_too_many_files_fails_closed() -> None:
    client = FakeGitHubClient(changed_files=[], labels=[], timeline_events=[], too_many_files=True)
    decision = evaluate_owner_signoff(
        client=client,
        pr_number=5,
        head_sha="cafe",
        event_action="opened",
        protected_globs=PROTECTED,
        owners=OWNERS,
    )
    assert decision.state == "failure"
    assert client.posted_statuses[-1][1] == "failure"


def _rest_client_with_files(rows: list[dict[str, object]]) -> GitHubRestSignoffClient:
    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params.get("page", "1"))
        start = (page - 1) * 100
        return httpx.Response(200, json=rows[start : start + 100])

    client = GitHubRestSignoffClient(repo="o/r", token="t")
    client.client = httpx.Client(
        base_url="https://api.github.test", transport=httpx.MockTransport(handler)
    )
    return client


def test_rename_out_of_protected_path_counts_as_protected() -> None:
    client = _rest_client_with_files(
        [
            {
                "filename": "docs/moved.sql",
                "previous_filename": "supabase/migrations/001.sql",
                "status": "renamed",
            }
        ]
    )
    paths = client.list_pr_files(1)
    assert "supabase/migrations/001.sql" in paths

    fake = FakeGitHubClient(changed_files=paths, labels=[], timeline_events=[])
    decision = evaluate_owner_signoff(
        client=fake,
        pr_number=1,
        head_sha="abc",
        event_action="opened",
        protected_globs=PROTECTED,
        owners=OWNERS,
    )
    assert decision.state == "failure"


def test_rest_client_raises_at_api_file_limit() -> None:
    rows = [{"filename": f"f{i}.txt"} for i in range(3000)]
    client = _rest_client_with_files(rows)
    try:
        client.list_pr_files(1)
    except TooManyFilesError:
        return
    raise AssertionError("expected TooManyFilesError")
