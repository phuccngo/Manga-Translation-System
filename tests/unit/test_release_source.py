"""TC-02: ReleaseSource compares as a set of groups and supports groupless chapters."""

from uuid import UUID

import pytest

from manga_translation.domain.release import ReleaseSource

pytestmark = pytest.mark.unit

MANGA = UUID("9d3d3403-1a87-4737-9803-bc3d99db1424")
GROUP_A = UUID("75c1b936-30b4-42f1-815c-0b2cb9d39f90")
GROUP_B = UUID("8d1eec15-5361-4b7b-94ed-f6868cc217d4")


def test_group_order_does_not_matter() -> None:
    first = ReleaseSource(MANGA, "fr", frozenset([GROUP_A, GROUP_B]))
    second = ReleaseSource(MANGA, "fr", frozenset([GROUP_B, GROUP_A]))
    assert first == second
    assert hash(first) == hash(second)
    assert not first.is_groupless


def test_different_group_sets_are_different_sources() -> None:
    assert ReleaseSource(MANGA, "fr", frozenset([GROUP_A])) != ReleaseSource(
        MANGA, "fr", frozenset([GROUP_A, GROUP_B])
    )
    assert ReleaseSource(MANGA, "fr", frozenset([GROUP_A])) != ReleaseSource(
        MANGA, "en", frozenset([GROUP_A])
    )


def test_groupless_source() -> None:
    source = ReleaseSource(MANGA, "en", frozenset())
    assert source.is_groupless


def test_language_is_required() -> None:
    with pytest.raises(ValueError, match="language"):
        ReleaseSource(MANGA, " ", frozenset())


def test_is_immutable() -> None:
    source = ReleaseSource(MANGA, "en", frozenset())
    with pytest.raises(AttributeError):
        source.language = "fr"  # type: ignore[misc]
