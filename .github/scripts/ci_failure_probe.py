"""TEMPORARY CI failure probe (Issue #9 TC-08), reverted: bandit B324 (High)."""

import hashlib


def digest() -> str:
    return hashlib.md5(b'probe').hexdigest()
