"""Issue #9: CI writes .env from .env.example with consistent random passwords."""

import itertools
from pathlib import Path

import pytest

import make_ci_env

pytestmark = pytest.mark.unit

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_each_distinct_token_gets_one_value() -> None:
    counter = itertools.count(1)
    example = "A=CHANGE_ME\nB=CHANGE_ME_APP\nURL=x://u:CHANGE_ME_APP@h/db\nC=CHANGE_ME\n"

    text, generated = make_ci_env.fill(example, lambda: f"s{next(counter)}")

    assert text == "A=s1\nB=s2\nURL=x://u:s2@h/db\nC=s1\n"
    assert generated == ["s1", "s2"]


def test_real_example_has_no_placeholder_left_and_role_passwords_match_urls() -> None:
    example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")

    counter = itertools.count(1)

    text, generated = make_ci_env.fill(example, lambda: f"secret{next(counter)}")
    values = dict(
        line.split("=", 1) for line in text.splitlines() if "=" in line and line[0] != "#"
    )

    assert "CHANGE_ME" not in text
    assert len(set(generated)) == len(generated) >= 3  # bootstrap, owner, application
    assert values["MTS_DB_APP_PASSWORD"] != values["MTS_DB_OWNER_PASSWORD"]
    assert f":{values['MTS_DB_APP_PASSWORD']}@" in values["DATABASE_URL"]
    assert f":{values['MTS_DB_OWNER_PASSWORD']}@" in values["MIGRATION_DATABASE_URL"]


def test_main_writes_output_and_masks_secrets(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    example = tmp_path / "example"
    example.write_text("P=CHANGE_ME\n", encoding="utf-8")
    output = tmp_path / ".env"

    assert make_ci_env.main(["--example", str(example), "--output", str(output)]) == 0

    password = output.read_text(encoding="utf-8").strip().removeprefix("P=")
    assert len(password) == 48
    assert f"::add-mask::{password}" in capsys.readouterr().out
