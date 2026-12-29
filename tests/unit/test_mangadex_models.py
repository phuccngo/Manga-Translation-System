"""TC-02: MangaDex models handle null/decimal chapters, missing includes and bad bodies."""

from typing import Any
from uuid import UUID

import pytest

from manga_translation.ingestion.mangadex.config import MangaDexClientConfig
from manga_translation.ingestion.mangadex.errors import (
    MangaDexApiError,
    MangaDexPaginationLimitError,
    MangaDexResponseError,
)
from manga_translation.ingestion.mangadex.models import (
    AtHomeReport,
    Manga,
    is_mangadex_org_url,
    parse_at_home,
    parse_chapter,
    parse_chapter_list,
    parse_manga,
)
from tests import mangadex_fixtures

pytestmark = pytest.mark.unit


def _chapter_body() -> Any:
    return mangadex_fixtures.load("chapter_decimal.json")


def test_oneshot_chapter_number_is_null() -> None:
    # No live oneshot sample was found; the recorded chapter is edited instead.
    body = _chapter_body()
    body["data"]["attributes"]["chapter"] = None
    body["data"]["attributes"]["volume"] = None
    chapter = parse_chapter(body)
    assert chapter.chapter is None
    assert chapter.volume is None


def test_chapter_without_uploader_or_manga_relationship() -> None:
    body = _chapter_body()
    body["data"]["relationships"] = [
        r for r in body["data"]["relationships"] if r["type"] == "scanlation_group"
    ]
    chapter = parse_chapter(body)
    assert chapter.uploader is None
    assert chapter.manga_id is None


def test_uploader_without_attributes_keeps_the_id() -> None:
    body = _chapter_body()
    for rel in body["data"]["relationships"]:
        if rel["type"] == "user":
            del rel["attributes"]
    chapter = parse_chapter(body)
    assert chapter.uploader is not None
    assert chapter.uploader.username is None


def test_group_without_includes_is_rejected() -> None:
    body = _chapter_body()
    for rel in body["data"]["relationships"]:
        if rel["type"] == "scanlation_group":
            del rel["attributes"]
    with pytest.raises(MangaDexResponseError, match="includes"):
        parse_chapter(body)


def test_unknown_fields_are_ignored() -> None:
    body = _chapter_body()
    body["data"]["attributes"]["somethingNew"] = 1
    assert parse_chapter(body).chapter == "152.5"


def test_unavailable_chapter_is_not_downloadable() -> None:
    body = _chapter_body()
    body["data"]["attributes"]["isUnavailable"] = True
    assert not parse_chapter(body).is_downloadable


@pytest.mark.parametrize(
    "body",
    [
        [],
        {"result": "ok"},
        {"data": {"id": "not-a-uuid", "type": "chapter", "attributes": {}}},
        {"data": {"id": "cf36caad-2c81-455a-96c1-1f0f89b5e3f9", "type": "chapter"}},
    ],
)
def test_malformed_chapter_body_raises_response_error(body: Any) -> None:
    with pytest.raises(MangaDexResponseError, match="Unexpected MangaDex chapter"):
        parse_chapter(body)


def test_malformed_listing_and_at_home_raise_response_error() -> None:
    with pytest.raises(MangaDexResponseError, match="chapter list"):
        parse_chapter_list({"data": [], "total": "many"})
    with pytest.raises(MangaDexResponseError, match="at-home"):
        parse_at_home({"baseUrl": "https://x.mangadex.network"})


def test_manga_drops_empty_languages_and_last_chapter() -> None:
    body = mangadex_fixtures.load("manga.json")
    attrs = body["data"]["attributes"]
    attrs["availableTranslatedLanguages"] = ["en", None, "vi"]
    attrs["lastChapter"] = ""
    manga = parse_manga(body)
    assert manga.available_translated_languages == ("en", "vi")
    assert manga.last_chapter is None


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ({"ja": "日本語", "en": "English"}, "English"),
        ({"ja": "日本語"}, "日本語"),
        ({"ko": "한국어"}, "한국어"),
        ({}, "cf36caad-2c81-455a-96c1-1f0f89b5e3f9"),
    ],
)
def test_display_title(title: dict[str, str], expected: str) -> None:
    manga = Manga(id=UUID("cf36caad-2c81-455a-96c1-1f0f89b5e3f9"), title=title)
    assert manga.display_title() == expected


def test_page_urls_in_original_quality() -> None:
    server = parse_at_home(mangadex_fixtures.load("at_home_server.json"))
    urls = server.page_urls()
    assert len(urls) == 7
    assert urls[0] == f"{server.base_url}/data/{server.hash}/{server.data[0]}"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://uploads.mangadex.org/data/x/1.png", True),
        ("https://mangadex.org/x", True),
        ("https://abc.mangadex.network/data/x/1.png", False),
        ("https://notmangadex.org/x", False),
        ("https://mangadex.org.evil.example/x", False),
    ],
)
def test_is_mangadex_org_url(url: str, expected: bool) -> None:
    assert is_mangadex_org_url(url) is expected


def test_report_rejects_negative_sizes() -> None:
    with pytest.raises(ValueError, match="greater than or equal to 0"):
        AtHomeReport(
            url="https://a.mangadex.network/x", success=True, cached=False, bytes=-1, duration=1
        )


@pytest.mark.parametrize(
    "kwargs",
    [
        {"user_agent": " "},
        {"requests_per_second": 0},
        {"at_home_requests_per_minute": -1},
        {"max_retries": -1},
        {"timeout_seconds": 0},
    ],
)
def test_invalid_client_config_is_rejected(kwargs: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="must"):
        MangaDexClientConfig(**kwargs)


def test_error_messages() -> None:
    api = MangaDexApiError("GET", "/manga/x", 400, ["bad", "worse"])
    assert str(api) == "MangaDex GET /manga/x failed with HTTP 400: bad; worse"
    assert "no detail" in str(MangaDexApiError("GET", "/x", 500, []))
    limit = MangaDexPaginationLimitError("/chapter", 12000, 10000)
    assert limit.total == 12000
    assert "split the query" in str(limit)


@pytest.mark.parametrize("value", [None, "", "missing"])
def test_missing_language_is_none(value: str | None) -> None:
    body = _chapter_body()
    if value == "missing":
        del body["data"]["attributes"]["translatedLanguage"]
    else:
        body["data"]["attributes"]["translatedLanguage"] = value
    assert parse_chapter(body).translated_language is None
