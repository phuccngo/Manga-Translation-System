"""Gate on a SARIF report: fail when a result has one of the given levels.

Tools write every finding to SARIF (uploaded to GitHub Code Scanning); this script applies
the threshold of docs/CI-CD.md §3 and writes a job summary. A result without ``level``
counts as ``warning`` (SARIF 2.1.0 default).

    python3 .github/scripts/sarif_gate.py reports/bandit.sarif --tool bandit --fail-on error

Standard library only.
"""

import argparse
import json
import os
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

LEVELS = ("error", "warning", "note", "none")
DEFAULT_LEVEL = "warning"


@dataclass(frozen=True)
class Finding:
    rule: str
    level: str
    location: str
    message: str


def findings(sarif: dict[str, Any]) -> list[Finding]:
    """Flatten the results of every run in a SARIF document."""
    found: list[Finding] = []
    for run in sarif.get("runs", []):
        for result in run.get("results", []):
            location = "?"
            locations = result.get("locations") or []
            if locations:
                physical = locations[0].get("physicalLocation", {})
                uri = physical.get("artifactLocation", {}).get("uri", "?")
                line = physical.get("region", {}).get("startLine")
                location = f"{uri}:{line}" if line else uri
            message = str(result.get("message", {}).get("text", "")).splitlines()
            found.append(
                Finding(
                    rule=str(result.get("ruleId", "?")),
                    level=str(result.get("level", DEFAULT_LEVEL)),
                    location=location,
                    message=message[0] if message else "",
                )
            )
    return found


def summary_markdown(tool: str, found: list[Finding], fail_on: set[str]) -> str:
    blocking = [f for f in found if f.level in fail_on]
    verdict = "FAILED" if blocking else "PASSED"
    counts = Counter(f.level for f in found)
    lines = [
        f"### {tool}: {verdict}",
        "",
        f"Fails on: {', '.join(sorted(fail_on))}. "
        + ", ".join(f"{level}: {counts.get(level, 0)}" for level in LEVELS),
        "",
    ]
    if found:
        lines += ["| Level | Rule | Location | Message |", "|---|---|---|---|"]
        for f in sorted(found, key=lambda f: LEVELS.index(f.level) if f.level in LEVELS else 9):
            message = f.message.replace("|", "\\|")
            lines.append(f"| {f.level} | `{f.rule}` | `{f.location}` | {message} |")
    return "\n".join(lines) + "\n\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("report", type=Path)
    parser.add_argument("--tool", required=True)
    parser.add_argument(
        "--fail-on",
        action="append",
        choices=LEVELS,
        required=True,
        help="SARIF level that fails the gate (repeatable)",
    )
    args = parser.parse_args(argv)

    if not args.report.is_file():
        print(f"::error::{args.tool}: SARIF report {args.report} was not produced")
        return 2
    found = findings(json.loads(args.report.read_text(encoding="utf-8")))
    fail_on = set(args.fail_on)

    for f in found:
        kind = "error" if f.level in fail_on else "warning"
        print(f"::{kind}::{args.tool} {f.rule} ({f.level}) at {f.location}: {f.message}")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as summary:
            summary.write(summary_markdown(args.tool, found, fail_on))

    blocking = sum(f.level in fail_on for f in found)
    print(f"{args.tool}: {len(found)} findings, {blocking} at {sorted(fail_on)}")
    return 1 if blocking else 0


if __name__ == "__main__":
    sys.exit(main())
