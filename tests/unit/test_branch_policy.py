"""Issue #9 AC-04: the CI branch policy (.github/scripts/branch_policy.py)."""

import json
from pathlib import Path

import pytest

import branch_policy

pytestmark = pytest.mark.unit

BRANCH = "chore/issue-9-ci-quality-gates"


def _check(
    branch: str = BRANCH,
    body: str = "Summary.\n\nCloses #9\n",
    *,
    handoffs: frozenset[int] = frozenset({9}),
    state: str = "OPEN",
) -> list[str]:
    return branch_policy.check(
        branch,
        body,
        handoff_exists=lambda issue: issue in handoffs,
        issue_state=lambda issue: state,
    )


def test_valid_pull_request_passes() -> None:
    assert _check() == []


@pytest.mark.parametrize("body", ["closes #9", "CLOSES  #9", "Fixes nothing. Closes #9."])
def test_closes_keyword_is_case_insensitive(body: str) -> None:
    assert _check(body=body) == []


@pytest.mark.parametrize(
    "branch",
    [
        "main",
        "my-branch",
        "feature/issue-9-ci",  # unknown prefix
        "chore/issue-0-ci",  # issue numbers start at 1
        "chore/issue-9",  # no description
        "chore/issue-9-CI-Gates",  # not lower-case kebab-case
        "chore/issue-9-ci_gates",
        "chore/issue-9-ci--gates",
        "chore/issue-9-cổng",  # ASCII only
    ],
)
def test_bad_branch_name_fails(branch: str) -> None:
    errors = _check(branch=branch)

    assert len(errors) == 1
    assert "does not match" in errors[0]


def test_description_longer_than_40_characters_fails() -> None:
    long = "chore/issue-9-" + "-".join(["abcdefghi"] * 5)  # 49 characters

    errors = _check(branch=long)

    assert len(errors) == 1
    assert "the limit is 40" in errors[0]


def test_description_of_40_characters_passes() -> None:
    assert _check(branch="chore/issue-9-" + "a" * 40) == []


def test_missing_handoff_fails() -> None:
    errors = _check(handoffs=frozenset())

    assert errors == ["specs/handoff/ISSUE-9.md does not exist on the branch."]


@pytest.mark.parametrize("body", ["", "Refs #9", "Closes #90", "Closes 9", "closes#9"])
def test_body_without_closes_for_branch_issue_fails(body: str) -> None:
    errors = _check(body=body)

    assert any("must contain `Closes #9`" in error for error in errors), errors


def test_body_closing_another_issue_fails() -> None:
    errors = _check(body="Closes #9\nCloses #12")

    assert errors == ["The pull request body closes other Issues (#12); only #9."]


def test_closed_issue_fails() -> None:
    errors = _check(state="CLOSED")

    assert errors == ["Issue #9 is CLOSED, not OPEN."]


def test_reports_every_violation() -> None:
    errors = _check(body="", handoffs=frozenset(), state="CLOSED")

    assert len(errors) == 3


def _event(tmp_path: Path, branch: str, body: str | None, author: str = "someone") -> Path:
    path = tmp_path / "event.json"
    payload = {"pull_request": {"head": {"ref": branch}, "body": body, "user": {"login": author}}}
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_cli_passes_and_writes_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    handoff = tmp_path / "specs" / "handoff" / "ISSUE-9.md"
    handoff.parent.mkdir(parents=True)
    handoff.write_text("# HANDOFF\n", encoding="utf-8")
    summary = tmp_path / "summary.md"
    event = _event(tmp_path, BRANCH, "Closes #9")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    code = branch_policy.main(["--event", str(event), "--issue-state", "OPEN"])

    assert code == 0
    assert "passes" in capsys.readouterr().out
    assert summary.read_text(encoding="utf-8").startswith("### branch-policy: PASSED")


def test_cli_fails_with_github_error_annotations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    event = _event(tmp_path, BRANCH, None)  # empty body, no HANDOFF in tmp_path
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    code = branch_policy.main(["--event", str(event), "--issue-state", "OPEN"])

    out = capsys.readouterr().out
    assert code == 1
    assert out.count("::error::") == 2  # missing HANDOFF, missing `Closes #9`


def test_cli_rejects_non_pull_request_event(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    event = tmp_path / "push.json"
    event.write_text(json.dumps({"ref": "refs/heads/main"}), encoding="utf-8")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    assert branch_policy.main(["--event", str(event), "--issue-state", "OPEN"]) == 2


@pytest.mark.parametrize(
    ("author", "branch", "exempt"),
    [
        ("dependabot[bot]", "dependabot/uv/python-dependencies-1a2b", True),
        ("dependabot[bot]", "chore/issue-9-ci-quality-gates", False),  # branch not Dependabot's
        ("someone", "dependabot/uv/python-dependencies-1a2b", False),  # author not Dependabot
        ("dependabot", "dependabot/uv/x", False),  # not the bot account
    ],
)
def test_dependabot_exemption_needs_author_and_branch(
    author: str, branch: str, exempt: bool
) -> None:
    assert branch_policy.is_dependabot(author, branch) is exempt


def test_cli_exempts_dependabot_pull_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    summary = tmp_path / "summary.md"
    event = _event(
        tmp_path, "dependabot/uv/python-dependencies-1a2b", "Bumps x.", "dependabot[bot]"
    )
    monkeypatch.chdir(tmp_path)  # no HANDOFF, no Closes: would fail without the exemption
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    code = branch_policy.main(["--event", str(event), "--issue-state", "CLOSED"])

    assert code == 0
    assert "::notice::" in capsys.readouterr().out
    assert summary.read_text(encoding="utf-8").startswith("### branch-policy: EXEMPT (Dependabot)")


def test_cli_does_not_exempt_dependabot_branch_from_another_author(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    event = _event(tmp_path, "dependabot/uv/x", "", "someone")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)

    assert branch_policy.main(["--event", str(event), "--issue-state", "OPEN"]) == 1
