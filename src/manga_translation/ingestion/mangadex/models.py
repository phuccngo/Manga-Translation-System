"""Typed views of MangaDex API responses.

These are adapter DTOs of ``ingestion``; the domain entities (manga, chapter, release
source) are decided with the release summary Issue. Parsing ignores unknown fields so that
additions to the API do not break ingestion; missing required fields raise
``MangaDexResponseError``.

Facts checked against the live API (2026-12-29, see docs/ARCHITECTURE.md section 4.1):
``chapter`` and ``volume`` are strings and may be null or decimal (``"152.5"``); licensed
chapters have ``externalUrl`` and ``pages == 0``; a chapter may list several scanlation
groups; uploader and groups are present only with ``includes[]``.
"""

from collections.abc import Callable
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.alias_generators import to_camel

from manga_translation.ingestion.mangadex.errors import MangaDexResponseError


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")


class _Raw(BaseModel):
    """Raw API objects: camelCase aliases, unknown fields ignored.

    Raw models are only built with ``model_validate`` from API bodies, never with keyword
    arguments, so the pydantic mypy plugin's dynamic-alias check does not apply here.
    """

    model_config = ConfigDict(  # type: ignore[pydantic-alias]
        frozen=True, extra="ignore", alias_generator=to_camel
    )


# --------------------------------------------------------------------------- public models


class ScanlationGroup(_Model):
    id: UUID
    name: str


class Uploader(_Model):
    """User who uploaded a chapter. Not the translator (CLAUDE.md invariant 5)."""

    id: UUID
    username: str | None = None


class Manga(_Model):
    id: UUID
    title: dict[str, str]
    alt_titles: tuple[dict[str, str], ...] = ()
    status: str | None = None
    last_chapter: str | None = None
    original_language: str | None = None
    content_rating: str | None = None
    available_translated_languages: tuple[str, ...] = ()
    latest_uploaded_chapter: UUID | None = None

    def display_title(self, preferred: tuple[str, ...] = ("en", "ja-ro", "ja")) -> str:
        """Title in the first preferred language present, else any title, else the ID."""
        for lang in preferred:
            if self.title.get(lang):
                return self.title[lang]
        return next((t for t in self.title.values() if t), str(self.id))


class Chapter(_Model):
    id: UUID
    manga_id: UUID | None
    chapter: str | None
    """Chapter number as published: may be null (oneshot) or decimal ("10.5")."""
    volume: str | None = None
    title: str | None = None
    translated_language: str | None
    """None when MangaDex gives no language; callers must report it, never guess."""
    version: int
    pages: int
    external_url: str | None = None
    """Set for chapters hosted elsewhere (e.g. MangaPlus): they cannot be downloaded."""
    is_unavailable: bool = False
    publish_at: datetime
    readable_at: datetime
    created_at: datetime
    updated_at: datetime
    groups: tuple[ScanlationGroup, ...] = ()
    uploader: Uploader | None = None

    @property
    def is_downloadable(self) -> bool:
        """MangaDex hosts the pages: no external URL, not unavailable, at least one page."""
        return self.external_url is None and not self.is_unavailable and self.pages > 0


class ChapterList(_Model):
    chapters: tuple[Chapter, ...]
    total: int
    offset: int
    limit: int


class AtHomeServer(_Model):
    base_url: str
    hash: str
    data: tuple[str, ...]
    data_saver: tuple[str, ...]

    def page_urls(self, *, data_saver: bool = False) -> list[str]:
        """Image URLs in reading order (``data`` = original quality)."""
        quality, files = ("data-saver", self.data_saver) if data_saver else ("data", self.data)
        base = self.base_url.rstrip("/")
        return [f"{base}/{quality}/{self.hash}/{name}" for name in files]

    @property
    def needs_report(self) -> bool:
        """MangaDex asks for a report for each image from a base URL outside mangadex.org."""
        return not is_mangadex_org_url(self.base_url)


class AtHomeReport(_Model):
    """Body of ``POST https://api.mangadex.network/report`` (one per image request)."""

    url: str
    success: bool
    cached: bool
    """True if and only if the image response had an ``X-Cache`` header starting with HIT."""
    bytes: int = Field(ge=0)
    duration: int = Field(ge=0)
    """Milliseconds for the complete retrieval (not time to first byte)."""


def is_mangadex_org_url(url: str) -> bool:
    """True for mangadex.org and its subdomains (no at-home report needed)."""
    host = (urlsplit(url).hostname or "").lower()
    return host == "mangadex.org" or host.endswith(".mangadex.org")


# --------------------------------------------------------------------------- raw API shapes


class _RawRelationship(_Raw):
    id: UUID
    type: str
    attributes: dict[str, Any] | None = None


class _RawEntity(_Raw):
    id: UUID
    type: str
    attributes: dict[str, Any]
    relationships: list[_RawRelationship] = []


class _RawMangaAttributes(_Raw):
    title: dict[str, str]
    alt_titles: list[dict[str, str]] = []
    status: str | None = None
    last_chapter: str | None = None
    original_language: str | None = None
    content_rating: str | None = None
    available_translated_languages: list[str | None] = []
    latest_uploaded_chapter: UUID | None = None


class _RawChapterAttributes(_Raw):
    chapter: str | None = None
    volume: str | None = None
    title: str | None = None
    translated_language: str | None = None
    version: int
    pages: int
    external_url: str | None = None
    is_unavailable: bool = False
    publish_at: datetime
    readable_at: datetime
    created_at: datetime
    updated_at: datetime


class _RawGroupAttributes(_Raw):
    name: str


class _RawUserAttributes(_Raw):
    username: str | None = None


class _RawChapterList(_Raw):
    data: list[_RawEntity]
    total: int
    offset: int
    limit: int


class _RawAtHomeChapter(_Raw):
    hash: str
    data: list[str]
    data_saver: list[str]


class _RawAtHome(_Raw):
    base_url: str
    chapter: _RawAtHomeChapter


# --------------------------------------------------------------------------- parsing


def parse_manga(body: Any) -> Manga:
    """Parse the body of ``GET /manga/{id}``."""
    return _parse(_manga_from_body, body, "manga")


def parse_chapter(body: Any) -> Chapter:
    """Parse the body of ``GET /chapter/{id}``."""
    return _parse(_chapter_from_body, body, "chapter")


def parse_chapter_list(body: Any) -> ChapterList:
    """Parse the body of ``GET /chapter`` (one page of a listing)."""
    return _parse(_chapter_list_from_body, body, "chapter list")


def parse_at_home(body: Any) -> AtHomeServer:
    """Parse the body of ``GET /at-home/server/{chapterId}``."""
    return _parse(_at_home_from_body, body, "at-home server")


def _parse[T](build: Callable[[Any], T], body: Any, what: str) -> T:
    try:
        result = build(body)
    except (ValidationError, KeyError, TypeError) as exc:
        raise MangaDexResponseError(f"Unexpected MangaDex {what} response: {exc}") from exc
    return result


def _data(body: Any) -> _RawEntity:
    if not isinstance(body, dict):
        raise TypeError(f"expected a JSON object, got {type(body).__name__}")
    return _RawEntity.model_validate(body["data"])


def _manga_from_body(body: Any) -> Manga:
    entity = _data(body)
    attrs = _RawMangaAttributes.model_validate(entity.attributes)
    return Manga(
        id=entity.id,
        title=attrs.title,
        alt_titles=tuple(attrs.alt_titles),
        status=attrs.status,
        last_chapter=attrs.last_chapter or None,
        original_language=attrs.original_language,
        content_rating=attrs.content_rating,
        available_translated_languages=tuple(
            lang for lang in attrs.available_translated_languages if lang
        ),
        latest_uploaded_chapter=attrs.latest_uploaded_chapter,
    )


def _chapter_from_body(body: Any) -> Chapter:
    return _chapter_from_entity(_data(body))


def _chapter_from_entity(entity: _RawEntity) -> Chapter:
    attrs = _RawChapterAttributes.model_validate(entity.attributes)
    manga_id: UUID | None = None
    groups: list[ScanlationGroup] = []
    uploader: Uploader | None = None
    for rel in entity.relationships:
        if rel.type == "manga":
            manga_id = rel.id
        elif rel.type == "scanlation_group":
            if rel.attributes is None:
                raise MangaDexResponseError(
                    "scanlation_group relationship without attributes: request "
                    "includes[]=scanlation_group"
                )
            group = _RawGroupAttributes.model_validate(rel.attributes)
            groups.append(ScanlationGroup(id=rel.id, name=group.name))
        elif rel.type == "user":
            username = _RawUserAttributes.model_validate(rel.attributes or {}).username
            uploader = Uploader(id=rel.id, username=username)
    return Chapter(
        id=entity.id,
        manga_id=manga_id,
        chapter=attrs.chapter,
        volume=attrs.volume,
        title=attrs.title,
        translated_language=attrs.translated_language or None,
        version=attrs.version,
        pages=attrs.pages,
        external_url=attrs.external_url,
        is_unavailable=attrs.is_unavailable,
        publish_at=attrs.publish_at,
        readable_at=attrs.readable_at,
        created_at=attrs.created_at,
        updated_at=attrs.updated_at,
        groups=tuple(groups),
        uploader=uploader,
    )


def _chapter_list_from_body(body: Any) -> ChapterList:
    raw = _RawChapterList.model_validate(body)
    return ChapterList(
        chapters=tuple(_chapter_from_entity(entity) for entity in raw.data),
        total=raw.total,
        offset=raw.offset,
        limit=raw.limit,
    )


def _at_home_from_body(body: Any) -> AtHomeServer:
    raw = _RawAtHome.model_validate(body)
    return AtHomeServer(
        base_url=raw.base_url,
        hash=raw.chapter.hash,
        data=tuple(raw.chapter.data),
        data_saver=tuple(raw.chapter.data_saver),
    )
