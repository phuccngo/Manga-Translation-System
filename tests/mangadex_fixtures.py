"""Access to the MangaDex fixtures recorded from the live API (tests/fixtures/mangadex)."""

import copy
import json
from functools import cache
from pathlib import Path
from typing import Any

FIXTURES = Path(__file__).parent / "fixtures" / "mangadex"


@cache
def _read(name: str) -> Any:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def load(name: str) -> Any:
    """A fresh copy of a fixture body, safe to modify in a test."""
    return copy.deepcopy(_read(name))


def names() -> list[str]:
    return sorted(path.name for path in FIXTURES.glob("*.json"))
