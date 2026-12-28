"""Branch policy for pull requests (docs/CI-CD.md §2, CLAUDE.md §6-§7).

A pull request passes when:

1. its head branch matches ``{prefix}/issue-{id}-{description}`` (the git hooks use the same
   regex) with a description of at most 40 characters;
2. ``specs/handoff/ISSUE-{id}.md`` exists;
3. its body says ``Closes #{id}`` for the branch's Issue, and closes no other number;
4. Issue ``{id}`` is still open.

Exemption (user decision, Issue #9): Dependabot pull requests (author ``dependabot[bot]``
*and* a ``dependabot/`` branch) have no Issue or HANDOFF, so the rules above are not
applied to them; the job summary says so. All other gates still apply to them.

Run by ``.github/workflows/ci.yml`` on ``pull_request`` events::

    python .github/scripts/branch_policy.py            # reads $GITHUB_EVENT_PATH

Locally, with a saved or hand-written event payload::

    python .github/scripts/branch_policy.py --event event.json --issue-state OPEN

Standard library only; it never imports the application.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

BRANCH_RE = re.compile(
    r"^(?P<prefix>feat|fix|refactor|test|docs|chore|spike)/issue-(?P<id>[1-9][0-9]*)-"
    r"(?P<description>[a-z0-9]+(?:-[a-z0-9]+)*)$"
)
MAX_DESCRIPTION = 40
CLOSES_RE = re.compile(r"\bcloses\s+#(\d+)\b", re.IGNORECASE)
HANDOFF_PATH = "specs/handoff/ISSUE-{id}.md"
DEPENDABOT_LOGIN = "dependabot[bot]"
DEPENDABOT_BRANCH_PREFIX = "dependabot/"


def is_dependabot(author: str, branch: str) -> bool:
    """Both the author and the branch must be Dependabot's for the exemption."""
    return author == DEPENDABOT_LOGIN and branch.startswith(DEPENDABOT_BRANCH_PREFIX)


def check(
    branch: str,
    body: str,
    handoff_exists: Callable[[int], bool],
    issue_state: Callable[[int], str],
) -> list[str]:
    """Return the policy violations of a pull request; an empty list means it passes."""
    match = BRANCH_RE.fullmatch(branch)
    if match is None:
        return [
            f"Branch {branch!r} does not match {{feat|fix|refactor|test|docs|chore|spike}}"
            "/issue-{id}-{kebab-case-description} (docs/DEVELOPMENT.md section 3.1)."
        ]
    issue = int(match["id"])
    errors: list[str] = []

    description = match["description"]
    if len(description) > MAX_DESCRIPTION:
        errors.append(
            f"Branch description {description!r} has {len(description)} characters; "
            f"the limit is {MAX_DESCRIPTION} (CLAUDE.md section 7)."
        )

    if not handoff_exists(issue):
        errors.append(f"{HANDOFF_PATH.format(id=issue)} does not exist on the branch.")

    closes = {int(number) for number in CLOSES_RE.findall(body)}
    if issue not in closes:
        errors.append(f"The pull request body must contain `Closes #{issue}` (branch Issue).")
    others = sorted(closes - {issue})
    if others:
        listed = ", ".join(f"#{number}" for number in others)
        errors.append(f"The pull request body closes other Issues ({listed}); only #{issue}.")

    state = issue_state(issue)
    if state != "OPEN":
        errors.append(f"Issue #{issue} is {state}, not OPEN.")

    return errors


def _gh_issue_state(issue: int) -> str:
    """Issue state from the GitHub CLI (GH_TOKEN / GITHUB_TOKEN with issues: read)."""
    result = subprocess.run(
        ["gh", "issue", "view", str(issue), "--json", "state", "--jq", ".state"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    if result.returncode != 0:
        return f"unreadable ({result.stderr.strip() or 'gh exited ' + str(result.returncode)})"
    return result.stdout.strip()


def _write_summary(branch: str, errors: list[str], *, exempt: bool = False) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    verdict = "EXEMPT (Dependabot)" if exempt else ("FAILED" if errors else "PASSED")
    lines = [f"### branch-policy: {verdict}", "", f"Branch: `{branch}`", ""]
    if exempt:
        lines.append(
            "- ⏭️ Dependabot pull request: branch, HANDOFF and `Closes #id` rules not applied "
            "(docs/CI-CD.md section 2); all other gates still apply."
        )
    else:
        lines += [f"- ❌ {error}" for error in errors] or ["- ✅ all rules pass"]
    with open(path, "a", encoding="utf-8") as summary:
        summary.write("\n".join(lines) + "\n\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--event",
        default=os.environ.get("GITHUB_EVENT_PATH"),
        help="pull_request event payload (default: $GITHUB_EVENT_PATH)",
    )
    parser.add_argument(
        "--issue-state",
        help="use this Issue state instead of asking GitHub (local runs and tests)",
    )
    args = parser.parse_args(argv)
    if not args.event:
        parser.error("no event payload: pass --event or set GITHUB_EVENT_PATH")

    event = json.loads(Path(args.event).read_text(encoding="utf-8"))
    pull_request = event.get("pull_request")
    if not isinstance(pull_request, dict):
        print("::error::branch-policy runs on pull_request events only", file=sys.stderr)
        return 2
    branch = str(pull_request["head"]["ref"])
    body = str(pull_request.get("body") or "")
    author = str((pull_request.get("user") or {}).get("login") or "")

    if is_dependabot(author, branch):
        print(f"::notice::branch-policy: {branch} is a Dependabot pull request; rules not applied")
        _write_summary(branch, [], exempt=True)
        return 0

    def state(issue: int) -> str:
        return str(args.issue_state) if args.issue_state else _gh_issue_state(issue)

    errors = check(
        branch,
        body,
        handoff_exists=lambda issue: Path(HANDOFF_PATH.format(id=issue)).is_file(),
        issue_state=state,
    )
    for error in errors:
        print(f"::error::{error}")
    if not errors:
        print(f"branch-policy: {branch} passes")
    _write_summary(branch, errors)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
