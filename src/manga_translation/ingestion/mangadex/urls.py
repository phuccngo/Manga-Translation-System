"""Parse MangaDex web URLs entered by the user (FR-ING-01, FR-ING-05). Pure, no I/O.

Accepted, on ``mangadex.org`` or ``www.mangadex.org`` over http(s) or without a scheme:

- ``/title/{uuid}`` and ``/title/{uuid}/{slug}`` -> manga
- ``/chapter/{uuid}`` and ``/chapter/{uuid}/{page}`` -> chapter

A trailing slash, a query string, a fragment, upper case and surrounding spaces are
tolerated. Everything else is rejected with a reason, never guessed: other hosts
(including ``api.mangadex.org``), bare UUIDs (they do not say manga or chapter), legacy
numeric IDs and other page types.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from manga_translation.ingestion.mangadex.errors import MangaDexError

MAX_URL_LENGTH = 2048
ACCEPTED_HOSTS = frozenset({"mangadex.org", "www.mangadex.org"})

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE
)
_KINDS: dict[str, Literal["manga", "chapter"]] = {"title": "manga", "chapter": "chapter"}


class UrlRejection(StrEnum):
    EMPTY = "empty"
    TOO_LONG = "too_long"
    BARE_ID = "bare_id"
    SCHEME = "scheme"
    CREDENTIALS_OR_PORT = "credentials_or_port"
    HOST = "host"
    PAGE_TYPE = "page_type"
    LEGACY_ID = "legacy_id"
    INVALID_ID = "invalid_id"


_MESSAGES = {
    UrlRejection.EMPTY: "the URL is empty",
    UrlRejection.TOO_LONG: f"the URL is longer than {MAX_URL_LENGTH} characters",
    UrlRejection.BARE_ID: (
        "a bare ID does not say whether it is a manga or a chapter; paste the "
        "mangadex.org/title/... or mangadex.org/chapter/... URL"
    ),
    UrlRejection.SCHEME: "only http and https URLs are accepted",
    UrlRejection.CREDENTIALS_OR_PORT: "the URL must not contain a user name, password or port",
    UrlRejection.HOST: "only mangadex.org web URLs are accepted",
    UrlRejection.PAGE_TYPE: "only manga (/title/...) and chapter (/chapter/...) URLs are accepted",
    UrlRejection.LEGACY_ID: "legacy numeric MangaDex IDs are not supported; use the current URL",
    UrlRejection.INVALID_ID: "the ID in the URL is not a valid MangaDex UUID",
}


class MangaDexUrlError(MangaDexError):
    """The text is not a supported MangaDex manga or chapter URL."""

    def __init__(self, reason: UrlRejection) -> None:
        self.reason = reason
        super().__init__(f"Not a supported MangaDex URL: {_MESSAGES[reason]}")


@dataclass(frozen=True, slots=True)
class MangaDexUrl:
    kind: Literal["manga", "chapter"]
    id: UUID


def parse_mangadex_url(text: str) -> MangaDexUrl:
    """Return the kind and ID of a MangaDex manga or chapter URL, or raise MangaDexUrlError."""
    value = text.strip()
    if not value:
        raise MangaDexUrlError(UrlRejection.EMPTY)
    if len(value) > MAX_URL_LENGTH:
        raise MangaDexUrlError(UrlRejection.TOO_LONG)
    if _UUID_RE.match(value):
        raise MangaDexUrlError(UrlRejection.BARE_ID)

    if "://" not in value:
        if ":" in value.split("/", 1)[0] and not value.lower().startswith(("mangadex.", "www.")):
            # e.g. "javascript:..." or "ftp:..." without slashes
            raise MangaDexUrlError(UrlRejection.SCHEME)
        value = "https://" + value
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError as exc:
        raise MangaDexUrlError(UrlRejection.CREDENTIALS_OR_PORT) from exc
    if parts.scheme.lower() not in ("http", "https"):
        raise MangaDexUrlError(UrlRejection.SCHEME)
    if parts.username is not None or parts.password is not None or port is not None:
        raise MangaDexUrlError(UrlRejection.CREDENTIALS_OR_PORT)
    if (parts.hostname or "").lower() not in ACCEPTED_HOSTS:
        raise MangaDexUrlError(UrlRejection.HOST)

    segments = [s for s in parts.path.split("/") if s]
    if not segments or segments[0].lower() not in _KINDS:
        raise MangaDexUrlError(UrlRejection.PAGE_TYPE)
    kind = _KINDS[segments[0].lower()]
    if len(segments) < 2:
        raise MangaDexUrlError(UrlRejection.INVALID_ID)
    raw_id = segments[1]
    if raw_id.isdigit():
        raise MangaDexUrlError(UrlRejection.LEGACY_ID)
    if not _UUID_RE.match(raw_id):
        raise MangaDexUrlError(UrlRejection.INVALID_ID)
    return MangaDexUrl(kind=kind, id=UUID(raw_id.lower()))
