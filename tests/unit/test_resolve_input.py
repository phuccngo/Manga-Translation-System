"""TC-03: resolve_input with a fake MangaDex reader built from the recorded fixtures."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest

from manga_translation.application.ingest.mangadex import (
    create_mangadex_client,
    mangadex_client_config,
)
from manga_translation.application.ingest.resolve import (
    ChapterNotFoundError,
    GroupInfo,
    IncompleteChapterMetadataError,
    InvalidInputUrlError,
    MangaMismatchError,
    MangaNotFoundError,
    ResolvedChapter,
    ResolvedManga,
    ResolveFlag,
    UnsupportedLanguageError,
    resolve_input,
)
from manga_translation.config import Settings
from manga_translation.domain.release import ReleaseSource
from manga_translation.ingestion.mangadex.errors import (
    MangaDexApiError,
    MangaDexNotFoundError,
)
from manga_translation.ingestion.mangadex.models import (
    Chapter,
    Manga,
    parse_chapter,
    parse_manga,
)
from manga_translation.ingestion.mangadex.urls import UrlRejection
from tests import mangadex_fixtures

pytestmark = [pytest.mark.unit, pytest.mark.anyio]

MANGA_ID = UUID("9d3d3403-1a87-4737-9803-bc3d99db1424")
DECIMAL_ID = UUID("cf36caad-2c81-455a-96c1-1f0f89b5e3f9")
MULTI_ID = UUID("cddae261-7cda-48a1-9e28-abe726113488")
MULTI_MANGA_ID = UUID("77bee52c-d2d6-44ad-a33a-1734c1fe696a")
NO_GROUP_ID = UUID("af9a4326-9934-41bb-b666-fd5d8784fe4b")
EXTERNAL_ID = UUID("2fa99504-9691-4e51-be8f-57da9c431309")
NOW = datetime(2026, 12, 29, tzinfo=UTC)


class FakeReader:
    """In-memory MangaDexReader; unknown IDs raise MangaDexNotFoundError like the API."""

    def __init__(self, mangas: list[Manga], chapters: list[Chapter]) -> None:
        self.mangas = {m.id: m for m in mangas}
        self.chapters = {c.id: c for c in chapters}
        self.calls: list[tuple[str, UUID]] = []

    async def get_manga(self, manga_id: UUID) -> Manga:
        self.calls.append(("manga", manga_id))
        if manga_id not in self.mangas:
            raise MangaDexNotFoundError("GET", f"/manga/{manga_id}", 404, [])
        return self.mangas[manga_id]

    async def get_chapter(self, chapter_id: UUID) -> Chapter:
        self.calls.append(("chapter", chapter_id))
        if chapter_id not in self.chapters:
            raise MangaDexNotFoundError("GET", f"/chapter/{chapter_id}", 404, [])
        return self.chapters[chapter_id]


def _manga(manga_id: UUID = MANGA_ID) -> Manga:
    body = mangadex_fixtures.load("manga.json")
    body["data"]["id"] = str(manga_id)
    return parse_manga(body)


def _chapter(name: str = "chapter_decimal.json", **attributes: Any) -> Chapter:
    body = mangadex_fixtures.load(name)
    body["data"]["attributes"].update(attributes)
    return parse_chapter(body)


def _reader(*chapters: Chapter, mangas: tuple[Manga, ...] | None = None) -> FakeReader:
    return FakeReader(list(mangas) if mangas is not None else [_manga()], list(chapters))


def _url(kind: str, id_: UUID) -> str:
    return f"https://mangadex.org/{kind}/{id_}/some-slug"


async def _resolve_chapter(reader: FakeReader, chapter_id: UUID) -> ResolvedChapter:
    result = await resolve_input(_url("chapter", chapter_id), reader, now=NOW)
    assert isinstance(result, ResolvedChapter)
    return result


# --------------------------------------------------------------------------- manga


async def test_manga_url() -> None:
    reader = _reader()
    result = await resolve_input(_url("title", MANGA_ID), reader)
    assert isinstance(result, ResolvedManga)
    assert result.id == MANGA_ID
    assert result.title == "Ki ni Natteru Hito ga Otoko ja Nakatta"
    assert result.status == "ongoing"
    assert result.last_chapter is None
    assert result.original_language == "ja"
    assert "en" in result.available_languages
    assert not result.has_vietnamese
    assert reader.calls == [("manga", MANGA_ID)]


async def test_manga_with_vietnamese_release_is_reported() -> None:
    body = mangadex_fixtures.load("manga.json")
    body["data"]["attributes"]["availableTranslatedLanguages"].append("vi")
    result = await resolve_input(_url("title", MANGA_ID), _reader(mangas=(parse_manga(body),)))
    assert isinstance(result, ResolvedManga)
    assert result.has_vietnamese


async def test_missing_manga() -> None:
    with pytest.raises(MangaNotFoundError, match="does not exist") as excinfo:
        await resolve_input(_url("title", MANGA_ID), _reader(mangas=()))
    assert excinfo.value.manga_id == MANGA_ID
    assert isinstance(excinfo.value.__cause__, MangaDexNotFoundError)


async def test_manga_mismatch() -> None:
    other = UUID("00000000-0000-4000-8000-000000000001")
    reader = _reader(mangas=(_manga(other),))
    reader.mangas[MANGA_ID] = reader.mangas[other]
    with pytest.raises(MangaMismatchError):
        await resolve_input(_url("title", MANGA_ID), reader)


async def test_invalid_url() -> None:
    reader = _reader()
    with pytest.raises(InvalidInputUrlError, match="bare ID") as excinfo:
        await resolve_input(str(MANGA_ID), reader)
    assert excinfo.value.reason is UrlRejection.BARE_ID
    assert reader.calls == []


# --------------------------------------------------------------------------- chapter


async def test_chapter_url() -> None:
    chapter = _chapter()
    reader = _reader(chapter)
    result = await _resolve_chapter(reader, DECIMAL_ID)
    assert reader.calls == [("chapter", DECIMAL_ID), ("manga", MANGA_ID)]
    assert result.number == "152.5"
    assert result.language == "en"
    assert result.pages == 7
    assert result.manga.id == MANGA_ID
    assert result.groups == (GroupInfo(chapter.groups[0].id, "Rehashed Scans"),)
    assert result.source == ReleaseSource(MANGA_ID, "en", frozenset({chapter.groups[0].id}))
    assert result.uploader_name == "uploader-redacted"
    assert result.flags == frozenset()
    assert result.downloadable


async def test_chapter_released_by_several_groups() -> None:
    chapter = _chapter("chapter_multi_group.json")
    reader = _reader(chapter, mangas=(_manga(MULTI_MANGA_ID),))
    result = await _resolve_chapter(reader, MULTI_ID)
    assert {g.name for g in result.groups} == {"La Sky Land Team", "Terror Scanlation"}
    assert result.source.group_ids == frozenset(g.id for g in chapter.groups)
    assert result.source.language == "fr"


async def test_chapter_without_group_never_uses_the_uploader() -> None:
    chapter = _chapter("chapter_no_group.json")
    assert chapter.uploader is not None
    result = await _resolve_chapter(_reader(chapter), NO_GROUP_ID)
    assert result.flags == frozenset({ResolveFlag.NO_GROUP})
    assert result.source.is_groupless
    assert result.groups == ()
    assert chapter.uploader.id not in result.source.group_ids
    assert result.downloadable


async def test_external_chapter_is_not_downloadable() -> None:
    chapter = _chapter("chapter_external.json")
    manga_id = chapter.manga_id
    assert manga_id is not None
    result = await _resolve_chapter(_reader(chapter, mangas=(_manga(manga_id),)), EXTERNAL_ID)
    assert ResolveFlag.EXTERNAL in result.flags
    assert result.external_url is not None
    assert not result.downloadable


async def test_unavailable_chapter_is_not_downloadable() -> None:
    result = await _resolve_chapter(_reader(_chapter(isUnavailable=True)), DECIMAL_ID)
    assert ResolveFlag.UNAVAILABLE in result.flags
    assert not result.downloadable


async def test_chapter_without_pages_is_not_downloadable() -> None:
    result = await _resolve_chapter(_reader(_chapter(pages=0)), DECIMAL_ID)
    assert result.flags == frozenset()
    assert not result.downloadable


async def test_future_chapter_is_not_yet_readable() -> None:
    chapter = _chapter(readableAt="2027-01-05T00:00:00+00:00")
    result = await _resolve_chapter(_reader(chapter), DECIMAL_ID)
    assert ResolveFlag.NOT_YET_READABLE in result.flags


async def test_oneshot_and_empty_title() -> None:
    result = await _resolve_chapter(_reader(_chapter(chapter=None, title="")), DECIMAL_ID)
    assert result.number is None
    assert result.title is None


async def test_chapter_now_defaults_to_current_time() -> None:
    chapter = _chapter(readableAt="2999-01-01T00:00:00+00:00")
    result = await resolve_input(_url("chapter", DECIMAL_ID), _reader(chapter))
    assert isinstance(result, ResolvedChapter)
    assert ResolveFlag.NOT_YET_READABLE in result.flags


@pytest.mark.parametrize(
    ("change", "missing"),
    [
        ("no_manga", ("manga",)),
        ("no_language", ("language",)),
        ("both", ("manga", "language")),
    ],
)
async def test_missing_metadata_is_reported(change: str, missing: tuple[str, ...]) -> None:
    body = mangadex_fixtures.load("chapter_decimal.json")
    if change in ("no_manga", "both"):
        body["data"]["relationships"] = [
            r for r in body["data"]["relationships"] if r["type"] != "manga"
        ]
    if change in ("no_language", "both"):
        body["data"]["attributes"]["translatedLanguage"] = None
    reader = _reader(parse_chapter(body))
    with pytest.raises(IncompleteChapterMetadataError, match="cannot be resolved") as excinfo:
        await resolve_input(_url("chapter", DECIMAL_ID), reader)
    assert excinfo.value.missing == missing
    assert reader.calls == [("chapter", DECIMAL_ID)]


async def test_vietnamese_chapter_is_rejected() -> None:
    reader = _reader(_chapter(translatedLanguage="vi"))
    with pytest.raises(UnsupportedLanguageError, match="already in Vietnamese"):
        await resolve_input(_url("chapter", DECIMAL_ID), reader)
    assert reader.calls == [("chapter", DECIMAL_ID)]


async def test_missing_chapter() -> None:
    with pytest.raises(ChapterNotFoundError) as excinfo:
        await resolve_input(_url("chapter", DECIMAL_ID), _reader())
    assert excinfo.value.chapter_id == DECIMAL_ID


async def test_chapter_of_a_missing_manga() -> None:
    with pytest.raises(MangaNotFoundError):
        await resolve_input(_url("chapter", DECIMAL_ID), _reader(_chapter(), mangas=()))


async def test_other_api_errors_propagate() -> None:
    class FailingReader(FakeReader):
        async def get_chapter(self, chapter_id: UUID) -> Chapter:
            raise MangaDexApiError("GET", "/chapter/x", 503, [])

    with pytest.raises(MangaDexApiError):
        await resolve_input(_url("chapter", DECIMAL_ID), FailingReader([], []))


# --------------------------------------------------------------------------- config


def test_client_config_from_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/db")
    settings = Settings(
        _env_file=None,
        mangadex_api_base="https://api.mangadex.dev",
        mangadex_user_agent="Custom/1",
        mangadex_requests_per_second=2,
        mangadex_max_retries=0,
    )
    config = mangadex_client_config(settings)
    assert config.api_url == "https://api.mangadex.dev"
    assert config.user_agent == "Custom/1"
    assert config.requests_per_second == 2
    assert config.max_retries == 0
    assert config.report_url == settings.mangadex_report_url
    assert config.timeout_seconds == settings.mangadex_timeout_seconds
    assert config.at_home_requests_per_minute == settings.mangadex_at_home_requests_per_minute


async def test_create_client_uses_the_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/db")
    settings = Settings(_env_file=None, mangadex_user_agent="Custom/2")
    async with create_mangadex_client(settings) as client:
        assert client._config.user_agent == "Custom/2"
