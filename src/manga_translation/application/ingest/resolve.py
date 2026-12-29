"""Resolve a MangaDex URL entered by the user (FR-ING-01, FR-ING-05).

A manga URL is checked to exist. A chapter URL gives its manga, language and release
source (set of scanlation groups) for the user to confirm. Nothing is guessed: missing
metadata raises ``IncompleteChapterMetadataError`` naming the missing fields, and a chapter
without groups resolves with the ``NO_GROUP`` flag instead of borrowing the uploader
(CLAUDE.md invariant 5). Errors of the MangaDex API other than "not found" propagate
unchanged.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from manga_translation.domain.release import ReleaseSource
from manga_translation.ingestion.mangadex.errors import MangaDexError, MangaDexNotFoundError
from manga_translation.ingestion.mangadex.models import Chapter, Manga
from manga_translation.ingestion.mangadex.urls import (
    MangaDexUrlError,
    UrlRejection,
    parse_mangadex_url,
)

SourceError = MangaDexError
"""Base class of MangaDex errors (API, network, unexpected response) that resolving lets
through unchanged; callers such as the CLI catch it without importing ``ingestion``."""

VIETNAMESE = "vi"
"""Chapters already in Vietnamese are outside the system (OVR-03)."""


class MangaDexReader(Protocol):
    """What resolving needs from MangaDex; ``MangaDexClient`` provides it."""

    async def get_manga(self, manga_id: UUID) -> Manga: ...

    async def get_chapter(self, chapter_id: UUID) -> Chapter: ...


# --------------------------------------------------------------------------- results


class ResolveFlag(StrEnum):
    """Facts the user must see before confirming; none of them fails the resolve."""

    NO_GROUP = "no_group"
    """Uploaded without a scanlation group: the release source is the empty set."""
    EXTERNAL = "external"
    """Hosted elsewhere (``externalUrl``, e.g. MANGA Plus): cannot be downloaded."""
    UNAVAILABLE = "unavailable"
    """MangaDex marks the chapter unavailable: cannot be downloaded."""
    NOT_YET_READABLE = "not_yet_readable"
    """``readableAt`` is in the future: not released yet (FR-ING-03)."""


@dataclass(frozen=True, slots=True)
class GroupInfo:
    id: UUID
    name: str


@dataclass(frozen=True, slots=True)
class ResolvedManga:
    id: UUID
    title: str
    status: str | None
    last_chapter: str | None
    original_language: str | None
    available_languages: tuple[str, ...]

    @property
    def has_vietnamese(self) -> bool:
        """A Vietnamese release already exists on MangaDex (OVR-03: read it there)."""
        return VIETNAMESE in self.available_languages


@dataclass(frozen=True, slots=True)
class ResolvedChapter:
    id: UUID
    number: str | None
    """Chapter number as published; None for a oneshot."""
    volume: str | None
    title: str | None
    version: int
    pages: int
    readable_at: datetime
    language: str
    manga: ResolvedManga
    source: ReleaseSource
    groups: tuple[GroupInfo, ...]
    uploader_name: str | None
    """Who uploaded the chapter, for display only: not a translator, not in ``source``."""
    external_url: str | None
    flags: frozenset[ResolveFlag]

    @property
    def downloadable(self) -> bool:
        blocking = {ResolveFlag.EXTERNAL, ResolveFlag.UNAVAILABLE}
        return self.pages > 0 and not (self.flags & blocking)


Resolved = ResolvedManga | ResolvedChapter


# --------------------------------------------------------------------------- errors


class InputResolveError(Exception):
    """The input cannot be resolved; the message is meant for the user."""


class InvalidInputUrlError(InputResolveError):
    def __init__(self, reason: UrlRejection, message: str) -> None:
        self.reason = reason
        super().__init__(message)


class MangaNotFoundError(InputResolveError):
    def __init__(self, manga_id: UUID) -> None:
        self.manga_id = manga_id
        super().__init__(f"Manga {manga_id} does not exist on MangaDex")


class ChapterNotFoundError(InputResolveError):
    def __init__(self, chapter_id: UUID) -> None:
        self.chapter_id = chapter_id
        super().__init__(f"Chapter {chapter_id} does not exist on MangaDex")


class IncompleteChapterMetadataError(InputResolveError):
    def __init__(self, chapter_id: UUID, missing: tuple[str, ...]) -> None:
        self.chapter_id = chapter_id
        self.missing = missing
        super().__init__(
            f"Chapter {chapter_id} has no {' and no '.join(missing)} on MangaDex; "
            "it cannot be resolved without guessing"
        )


class UnsupportedLanguageError(InputResolveError):
    def __init__(self, chapter_id: UUID, language: str) -> None:
        self.chapter_id = chapter_id
        self.language = language
        super().__init__(
            f"Chapter {chapter_id} is already in Vietnamese ({language}); "
            "read it on MangaDex directly"
        )


class MangaMismatchError(InputResolveError):
    def __init__(self, requested: UUID, returned: UUID) -> None:
        self.requested = requested
        self.returned = returned
        super().__init__(f"MangaDex returned manga {returned} when asked for {requested}")


# --------------------------------------------------------------------------- use case


async def resolve_input(
    url: str, reader: MangaDexReader, *, now: datetime | None = None
) -> Resolved:
    """Resolve a MangaDex manga or chapter URL. ``now`` defaults to the current UTC time."""
    try:
        parsed = parse_mangadex_url(url)
    except MangaDexUrlError as exc:
        raise InvalidInputUrlError(exc.reason, str(exc)) from exc
    if parsed.kind == "manga":
        return await _resolve_manga(parsed.id, reader)
    return await _resolve_chapter(parsed.id, reader, now or datetime.now(UTC))


async def _resolve_manga(manga_id: UUID, reader: MangaDexReader) -> ResolvedManga:
    try:
        manga = await reader.get_manga(manga_id)
    except MangaDexNotFoundError as exc:
        raise MangaNotFoundError(manga_id) from exc
    if manga.id != manga_id:
        raise MangaMismatchError(manga_id, manga.id)
    return ResolvedManga(
        id=manga.id,
        title=manga.display_title(),
        status=manga.status,
        last_chapter=manga.last_chapter,
        original_language=manga.original_language,
        available_languages=manga.available_translated_languages,
    )


async def _resolve_chapter(
    chapter_id: UUID, reader: MangaDexReader, now: datetime
) -> ResolvedChapter:
    try:
        chapter = await reader.get_chapter(chapter_id)
    except MangaDexNotFoundError as exc:
        raise ChapterNotFoundError(chapter_id) from exc

    missing: list[str] = []
    if chapter.manga_id is None:
        missing.append("manga")
    if chapter.translated_language is None:
        missing.append("language")
    if chapter.manga_id is None or chapter.translated_language is None:
        raise IncompleteChapterMetadataError(chapter_id, tuple(missing))
    language = chapter.translated_language
    if language == VIETNAMESE:
        raise UnsupportedLanguageError(chapter_id, language)

    manga = await _resolve_manga(chapter.manga_id, reader)
    groups = tuple(GroupInfo(id=g.id, name=g.name) for g in chapter.groups)
    return ResolvedChapter(
        id=chapter.id,
        number=chapter.chapter,
        volume=chapter.volume,
        title=chapter.title or None,
        version=chapter.version,
        pages=chapter.pages,
        readable_at=chapter.readable_at,
        language=language,
        manga=manga,
        source=ReleaseSource(
            manga_id=manga.id,
            language=language,
            group_ids=frozenset(g.id for g in groups),
        ),
        groups=groups,
        uploader_name=chapter.uploader.username if chapter.uploader else None,
        external_url=chapter.external_url,
        flags=_flags(chapter, now),
    )


def _flags(chapter: Chapter, now: datetime) -> frozenset[ResolveFlag]:
    flags: set[ResolveFlag] = set()
    if not chapter.groups:
        flags.add(ResolveFlag.NO_GROUP)
    if chapter.external_url is not None:
        flags.add(ResolveFlag.EXTERNAL)
    if chapter.is_unavailable:
        flags.add(ResolveFlag.UNAVAILABLE)
    if chapter.readable_at > now:
        flags.add(ResolveFlag.NOT_YET_READABLE)
    return frozenset(flags)
