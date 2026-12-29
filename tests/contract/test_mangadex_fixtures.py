"""TC-03: every fixture recorded from the live MangaDex API parses into the typed models.

When MangaDex changes its responses, rerun ``scripts/record_mangadex_fixtures.py``: these
tests then show what the client no longer understands.
"""

from datetime import UTC, datetime
from uuid import UUID

import pytest

from manga_translation.ingestion.mangadex.models import (
    parse_at_home,
    parse_chapter,
    parse_chapter_list,
    parse_manga,
)
from tests import mangadex_fixtures

pytestmark = pytest.mark.contract

MANGA_ID = UUID("9d3d3403-1a87-4737-9803-bc3d99db1424")
REDACTED_USER_ID = UUID("00000000-0000-4000-8000-0000000000aa")


def test_all_expected_fixtures_are_present() -> None:
    assert mangadex_fixtures.names() == [
        "at_home_server.json",
        "chapter_decimal.json",
        "chapter_external.json",
        "chapter_list_page_1.json",
        "chapter_list_page_2.json",
        "chapter_list_page_3.json",
        "chapter_multi_group.json",
        "chapter_no_group.json",
        "error_not_found.json",
        "error_result_window.json",
        "manga.json",
    ]


def test_manga() -> None:
    manga = parse_manga(mangadex_fixtures.load("manga.json"))
    assert manga.id == MANGA_ID
    assert manga.display_title() == "Ki ni Natteru Hito ga Otoko ja Nakatta"
    assert manga.status == "ongoing"
    assert manga.original_language == "ja"
    assert "en" in manga.available_translated_languages
    assert manga.latest_uploaded_chapter is not None


def test_chapter_listing_pages_cover_every_chapter_once() -> None:
    pages = [
        parse_chapter_list(mangadex_fixtures.load(f"chapter_list_page_{n}.json")) for n in (1, 2, 3)
    ]
    assert [(p.offset, p.limit, p.total) for p in pages] == [
        (0, 100, 214),
        (100, 100, 214),
        (200, 100, 214),
    ]
    chapters = [c for page in pages for c in page.chapters]
    assert len(chapters) == 214
    assert len({c.id for c in chapters}) == 214
    assert {c.manga_id for c in chapters} == {MANGA_ID}
    assert {c.translated_language for c in chapters} == {"en"}
    # Chapters uploaded without a scanlation group exist and have no group relationship.
    assert sum(1 for c in chapters if not c.groups) == 12
    assert all(c.uploader is not None and c.uploader.id == REDACTED_USER_ID for c in chapters)
    assert all(c.readable_at <= datetime(2026, 12, 29, tzinfo=UTC) for c in chapters)
    decimals = [c.chapter for c in chapters if c.chapter and "." in c.chapter]
    assert "152.5" in decimals


def test_decimal_chapter() -> None:
    chapter = parse_chapter(mangadex_fixtures.load("chapter_decimal.json"))
    assert chapter.chapter == "152.5"
    assert chapter.manga_id == MANGA_ID
    assert chapter.pages == 7
    assert chapter.is_downloadable
    assert [g.name for g in chapter.groups] == ["Rehashed Scans"]
    assert chapter.uploader is not None
    assert chapter.uploader.username == "uploader-redacted"


def test_external_chapter_cannot_be_downloaded() -> None:
    chapter = parse_chapter(mangadex_fixtures.load("chapter_external.json"))
    assert chapter.external_url is not None
    assert chapter.external_url.startswith("https://mangaplus.shueisha.co.jp/")
    assert chapter.pages == 0
    assert not chapter.is_downloadable


def test_chapter_released_by_several_groups() -> None:
    chapter = parse_chapter(mangadex_fixtures.load("chapter_multi_group.json"))
    assert chapter.translated_language == "fr"
    assert [g.name for g in chapter.groups] == ["La Sky Land Team", "Terror Scanlation"]


def test_chapter_uploaded_without_a_group() -> None:
    chapter = parse_chapter(mangadex_fixtures.load("chapter_no_group.json"))
    assert chapter.chapter == "1"
    assert chapter.manga_id == MANGA_ID
    assert chapter.groups == ()
    assert chapter.uploader is not None
    assert chapter.uploader.id == REDACTED_USER_ID


def test_at_home_server() -> None:
    server = parse_at_home(mangadex_fixtures.load("at_home_server.json"))
    assert server.base_url.endswith(".mangadex.network")
    assert server.needs_report
    assert len(server.data) == len(server.data_saver) == 7
    urls = server.page_urls(data_saver=True)
    assert urls[0] == f"{server.base_url}/data-saver/{server.hash}/{server.data_saver[0]}"


@pytest.mark.parametrize(
    ("name", "status"), [("error_not_found.json", 404), ("error_result_window.json", 400)]
)
def test_error_bodies(name: str, status: int) -> None:
    body = mangadex_fixtures.load(name)
    assert body["result"] == "error"
    assert body["errors"][0]["status"] == status
    assert body["errors"][0]["detail"]
