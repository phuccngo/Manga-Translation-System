"""TC-01: every package of the scaffold can be imported."""

import importlib

import pytest

pytestmark = pytest.mark.unit

MODULES = [
    "manga_translation",
    "manga_translation.domain",
    "manga_translation.ingestion",
    "manga_translation.storage",
    "manga_translation.ocr",
    "manga_translation.context",
    "manga_translation.translation",
    "manga_translation.imaging",
    "manga_translation.output",
    "manga_translation.jobs",
    "manga_translation.application",
    "manga_translation.web",
    "manga_translation.config",
    "manga_translation.db",
]


@pytest.mark.parametrize("name", MODULES)
def test_module_imports(name: str) -> None:
    module = importlib.import_module(name)
    assert module.__name__ == name
