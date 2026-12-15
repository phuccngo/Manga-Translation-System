<!-- PR title: Conventional Commits, ending with [Issue #N], e.g. `docs: tighten workflow rules [Issue #3]`.
     Refer to items as "Issue #N" / "PR #N" in text; bare #N only in `Closes #N` / `Refs #N`. -->

## Issue

Closes #

HANDOFF: `specs/handoff/ISSUE-<id>.md`

## Summary

<!-- What changed and why, in a few bullets. -->

## Acceptance Criteria

<!-- Copy the Issue's ACs and tick the ones met, with evidence (test name, command output). -->

- [ ] AC-01:

## Tests run

<!-- Result: PASS (ran the real command/tool, output available) | FAIL | NOT RUN (reason).
     A substitute check is listed separately and never counts as PASS for the original test.
     Any NOT RUN must have been reported to and explicitly accepted by the owner. See docs/TESTING.md §7. -->

| Command | Result |
|---|---|
| | |

## Self-review

- [ ] Mọi AC đạt, HANDOFF đã finalize (`Completed — chờ merge`) trong commit cuối; không còn việc dở
- [ ] Checked PR/Issue state before every push (no push to a merged/closed PR or closed Issue)
- [ ] Không skip test; mọi `NOT RUN` đã báo và được người dùng chấp nhận
- [ ] Diff reviewed against `main` (whole Issue, not only the last commit)
- [ ] Findings classified (Critical / High / Medium / Low / Info); no open Critical/High
- [ ] No module-boundary violations
- [ ] No secrets, credentials, cookies, or runtime data committed
- [ ] Docs and HANDOFF updated

## Risks / follow-ups

<!-- Out-of-scope issues found → link the new Backlog Issues. -->

> Merge only after the owner's explicit approval.
