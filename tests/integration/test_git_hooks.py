"""Git hooks (.githooks/) in a throw-away repository: rules, per-step results, timings.

Each test copies the hooks into a temporary repository with a local bare remote and
runs real ``git commit`` / ``git push``. The push cases stop at the ref rules, before
any tool runs, so they never start pytest recursively.

Requires ``git`` and ``gitleaks`` in PATH; when missing the tests FAIL, never skip (OVR-15).
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[2]
VALID_BRANCH = "chore/issue-1-hook-test"
TIMING = r"\d+\.\d{2} s"


def _require(tool: str) -> None:
    if shutil.which(tool) is None:
        pytest.fail(
            f"'{tool}' is not in PATH; it is required to test the git hooks.", pytrace=False
        )


def _env() -> dict[str, str]:
    """Environment without GIT_* variables (pytest may itself run inside a git hook) and
    without GITHUB_STEP_SUMMARY (in CI the hooks under test must not write the job summary)."""
    return {
        k: v
        for k, v in os.environ.items()
        if not k.startswith("GIT_") and k != "GITHUB_STEP_SUMMARY"
    }


def _sh() -> str:
    """POSIX sh: from PATH, or the one shipped with Git for Windows."""
    found = shutil.which("sh")
    if found is not None:
        return found
    _require("git")
    git = Path(str(shutil.which("git"))).resolve()
    for candidate in (git.parents[1] / "bin" / "sh.exe", git.parents[1] / "usr" / "bin" / "sh.exe"):
        if candidate.is_file():
            return str(candidate)
    pytest.fail("No POSIX sh found (install Git for Windows or add sh to PATH).", pytrace=False)


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        env=_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    if check and result.returncode != 0:
        pytest.fail(
            f"git {' '.join(args)} failed:\n{result.stdout}\n{result.stderr}", pytrace=False
        )
    return result


def _make_repo(tmp_path: Path, branch: str) -> Path:
    """A repository on `branch` with one commit and a bare remote `origin`; hooks not active."""
    _require("git")
    _require("gitleaks")
    remote = tmp_path / "remote.git"
    repo = tmp_path / "work"
    _git(tmp_path, "init", "--bare", "--quiet", str(remote))
    _git(tmp_path, "init", "--quiet", "-b", branch, str(repo))
    for key, value in (
        ("user.name", "Hook Test"),
        ("user.email", "hook-test@example.invalid"),
        ("commit.gpgsign", "false"),
        ("core.autocrlf", "false"),
    ):
        _git(repo, "config", key, value)
    _git(repo, "remote", "add", "origin", str(remote))
    shutil.copytree(REPO_ROOT / ".githooks", repo / ".githooks")
    (repo / "README.txt").write_text("hook test\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "--quiet", "-m", "initial")
    return repo


def _enable_hooks(repo: Path) -> None:
    _git(repo, "config", "core.hooksPath", ".githooks")


def _commit_txt(repo: Path) -> subprocess.CompletedProcess[str]:
    (repo / "notes.txt").write_text("plain text, no secrets\n", encoding="utf-8")
    _git(repo, "add", "notes.txt")
    return _git(repo, "commit", "-m", "add notes", check=False)


def _output(result: subprocess.CompletedProcess[str]) -> str:
    return result.stdout + result.stderr


def test_pre_commit_blocks_main(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "main")
    _enable_hooks(repo)
    result = _commit_txt(repo)
    assert result.returncode != 0
    assert "committing directly on 'main' is not allowed" in _output(result)


def test_pre_commit_blocks_bad_branch_name(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, "my-feature")
    _enable_hooks(repo)
    result = _commit_txt(repo)
    assert result.returncode != 0
    assert "branch name 'my-feature' does not match" in _output(result)


def test_pre_commit_reports_each_step_with_timings(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, VALID_BRANCH)
    _enable_hooks(repo)
    result = _commit_txt(repo)
    out = _output(result)
    assert result.returncode == 0, out
    assert "SKIP [ruff format --check] no staged .py files" in out
    assert "SKIP [ruff check] no staged .py files" in out
    assert "SKIP [py_compile] no staged .py files" in out
    assert re.search(rf"PASS \[gitleaks\] {TIMING}", out), out
    assert "pre-commit summary" in out
    assert re.search(rf"PASS\s+gitleaks\s+{TIMING}", out), out
    assert re.search(rf"total\s+{TIMING}\s+-> PASSED \(4 steps\)", out), out
    assert "tests are run by pre-push" in out


def test_pre_push_blocks_main(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, VALID_BRANCH)
    _enable_hooks(repo)
    result = _git(repo, "push", "origin", "HEAD:main", check=False)
    assert result.returncode != 0
    assert "pushing to 'main' is not allowed" in _output(result)


def test_pre_push_blocks_bad_branch_name(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, VALID_BRANCH)
    _enable_hooks(repo)
    result = _git(repo, "push", "origin", "HEAD:my-feature", check=False)
    assert result.returncode != 0
    assert "branch name 'my-feature' does not match" in _output(result)


def test_pre_push_requires_handoff(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, VALID_BRANCH)
    _enable_hooks(repo)
    result = _git(repo, "push", "origin", f"HEAD:{VALID_BRANCH}", check=False)
    assert result.returncode != 0
    assert "'specs/handoff/ISSUE-1.md' is missing" in _output(result)


def test_pre_push_reports_nothing_to_push(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path, VALID_BRANCH)
    _git(repo, "push", "--quiet", "origin", f"HEAD:{VALID_BRANCH}")  # hooks not active yet
    _enable_hooks(repo)
    result = _git(repo, "push", "origin", f"HEAD:{VALID_BRANCH}", check=False)
    out = _output(result)
    assert result.returncode == 0, out
    assert "pre-push: nothing to push, checks skipped" in out


def test_step_summary_writes_github_job_summary(tmp_path: Path) -> None:
    """CI: with GITHUB_STEP_SUMMARY set, step_summary also appends a Markdown table."""
    summary = tmp_path / "summary.md"
    script = (
        ". .githooks/lib/steps.sh; "
        "step_run ok true; "
        "step_run bad sh -c 'exit 3'; "
        "step_skip skipped 'no a|b files'; "
        "step_summary demo"
    )
    result = subprocess.run(
        [_sh(), "-c", script],
        cwd=REPO_ROOT,
        env={**_env(), "GITHUB_STEP_SUMMARY": str(summary)},
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )

    assert result.returncode == 1, result.stdout + result.stderr
    assert "-> FAILED (1 of 3 steps)" in result.stdout  # terminal table unchanged
    markdown = summary.read_text(encoding="utf-8")
    assert markdown.startswith("### demo: FAILED (1 of 3 steps)\n"), markdown
    assert re.search(rf"\| ✅ PASS \| `ok` \| {TIMING} \|", markdown), markdown
    assert re.search(rf"\| ❌ FAIL \| `bad` \| {TIMING} \| exit 3 \|", markdown), markdown
    assert "| ⏭️ SKIP | `skipped` | - | no a\\|b files |" in markdown, markdown
    assert re.search(rf"\| \| \*\*total\*\* \| {TIMING} \| \|", markdown), markdown


def test_step_summary_without_github_leaves_no_markdown(tmp_path: Path) -> None:
    result = subprocess.run(
        [_sh(), "-c", ". .githooks/lib/steps.sh; step_run ok true; step_summary demo"],
        cwd=REPO_ROOT,
        env=_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "-> PASSED (1 steps)" in result.stdout
    assert "###" not in result.stdout
