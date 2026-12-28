"""TEMPORARY CI failure probe (Issue #9 TC-08), reverted: fails only on GitHub Actions."""

import os

import pytest

pytestmark = pytest.mark.unit


def test_fails_on_github_actions() -> None:
    assert os.environ.get('GITHUB_ACTIONS') != 'true', 'deliberate CI failure probe'
