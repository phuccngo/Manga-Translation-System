"""Issue #9 AC-05: SARIF threshold gate used for bandit and semgrep."""

import json
from pathlib import Path
from typing import Any

import pytest

import sarif_gate

pytestmark = pytest.mark.unit


def _result(rule: str, level: str | None, uri: str = "src/a.py", line: int = 3) -> dict[str, Any]:
    result: dict[str, Any] = {
        "ruleId": rule,
        "message": {"text": f"{rule} message | with pipe\nsecond line"},
        "locations": [
            {"physicalLocation": {"artifactLocation": {"uri": uri}, "region": {"startLine": line}}}
        ],
    }
    if level is not None:
        result["level"] = level
    return result


def _sarif(*results: dict[str, Any]) -> dict[str, Any]:
    return {
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": "t"}}, "results": list(results)}],
    }


def _write(tmp_path: Path, sarif: dict[str, Any]) -> Path:
    path = tmp_path / "report.sarif"
    path.write_text(json.dumps(sarif), encoding="utf-8")
    return path


def test_missing_level_counts_as_warning() -> None:
    found = sarif_gate.findings(_sarif(_result("B301", None)))

    assert found == [
        sarif_gate.Finding("B301", "warning", "src/a.py:3", "B301 message | with pipe")
    ]


def test_passes_when_no_result_has_a_failing_level(tmp_path: Path) -> None:
    report = _write(tmp_path, _sarif(_result("B404", "note"), _result("B301", None)))

    assert sarif_gate.main([str(report), "--tool", "bandit", "--fail-on", "error"]) == 0


def test_fails_on_error_level_and_writes_summary(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    report = _write(tmp_path, _sarif(_result("B324", "error"), _result("B404", "note")))
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    code = sarif_gate.main([str(report), "--tool", "bandit", "--fail-on", "error"])

    out = capsys.readouterr().out
    assert code == 1
    assert "::error::bandit B324 (error) at src/a.py:3" in out
    assert "::warning::bandit B404 (note)" in out
    markdown = summary.read_text(encoding="utf-8")
    assert markdown.startswith("### bandit: FAILED\n")
    assert "error: 1, warning: 0, note: 1, none: 0" in markdown
    assert "B324 message \\| with pipe" in markdown


def test_several_failing_levels(tmp_path: Path) -> None:
    report = _write(tmp_path, _sarif(_result("r", "warning")))

    args = [str(report), "--tool", "semgrep", "--fail-on", "error", "--fail-on", "warning"]
    assert sarif_gate.main(args) == 1


def test_missing_report_fails(tmp_path: Path) -> None:
    assert sarif_gate.main([str(tmp_path / "none.sarif"), "--tool", "x", "--fail-on", "error"]) == 2


def test_empty_report_passes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    report = _write(tmp_path, _sarif())

    assert sarif_gate.main([str(report), "--tool", "semgrep", "--fail-on", "error"]) == 0
