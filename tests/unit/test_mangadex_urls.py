"""TC-01: MangaDex URL parser accepts manga/chapter web URLs and rejects the rest."""

from uuid import UUID

import pytest

from manga_translation.ingestion.mangadex.errors import MangaDexError
from manga_translation.ingestion.mangadex.urls import (
    MangaDexUrl,
    MangaDexUrlError,
    UrlRejection,
    parse_mangadex_url,
)

pytestmark = pytest.mark.unit

MANGA = "9d3d3403-1a87-4737-9803-bc3d99db1424"
CHAPTER = "cf36caad-2c81-455a-96c1-1f0f89b5e3f9"


@pytest.mark.parametrize(
    ("text", "kind", "id_"),
    [
        (f"https://mangadex.org/title/{MANGA}", "manga", MANGA),
        (f"https://mangadex.org/title/{MANGA}/ki-ni-natteru-hito", "manga", MANGA),
        (f"https://mangadex.org/title/{MANGA}/", "manga", MANGA),
        (f"https://mangadex.org/title/{MANGA}?tab=chapters", "manga", MANGA),
        (f"https://mangadex.org/title/{MANGA}#comments", "manga", MANGA),
        (f"http://mangadex.org/title/{MANGA}", "manga", MANGA),
        (f"https://www.mangadex.org/title/{MANGA}", "manga", MANGA),
        (f"mangadex.org/title/{MANGA}", "manga", MANGA),
        (f"www.mangadex.org/title/{MANGA}", "manga", MANGA),
        (f"  https://mangadex.org/title/{MANGA}  \n", "manga", MANGA),
        (f"HTTPS://MangaDex.ORG/Title/{MANGA.upper()}", "manga", MANGA),
        (f"https://mangadex.org/chapter/{CHAPTER}", "chapter", CHAPTER),
        (f"https://mangadex.org/chapter/{CHAPTER}/1", "chapter", CHAPTER),
        (f"https://mangadex.org/chapter/{CHAPTER}/7?x=1", "chapter", CHAPTER),
        (f"mangadex.org/chapter/{CHAPTER}", "chapter", CHAPTER),
    ],
)
def test_accepted_urls(text: str, kind: str, id_: str) -> None:
    assert parse_mangadex_url(text) == MangaDexUrl(kind=kind, id=UUID(id_))  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        ("", UrlRejection.EMPTY),
        ("   ", UrlRejection.EMPTY),
        ("https://mangadex.org/title/" + "a" * 2100, UrlRejection.TOO_LONG),
        (MANGA, UrlRejection.BARE_ID),
        (f"ftp://mangadex.org/title/{MANGA}", UrlRejection.SCHEME),
        (f"javascript:alert(1)//{MANGA}", UrlRejection.SCHEME),
        (f"https://user:pw@mangadex.org/title/{MANGA}", UrlRejection.CREDENTIALS_OR_PORT),
        (f"https://mangadex.org:8443/title/{MANGA}", UrlRejection.CREDENTIALS_OR_PORT),
        (f"https://mangadex.org:bad/title/{MANGA}", UrlRejection.CREDENTIALS_OR_PORT),
        (f"https://api.mangadex.org/manga/{MANGA}", UrlRejection.HOST),
        (f"https://canary.mangadex.org/title/{MANGA}", UrlRejection.HOST),
        (f"https://mangadex.dev/title/{MANGA}", UrlRejection.HOST),
        (f"https://mangadex.org.evil.example/title/{MANGA}", UrlRejection.HOST),
        (f"https://notmangadex.org/title/{MANGA}", UrlRejection.HOST),
        (f"https://example.com/?u=https://mangadex.org/title/{MANGA}", UrlRejection.HOST),
        ("https://mangadex.org/", UrlRejection.PAGE_TYPE),
        (f"https://mangadex.org/manga/{MANGA}", UrlRejection.PAGE_TYPE),
        (f"https://mangadex.org/group/{MANGA}", UrlRejection.PAGE_TYPE),
        (f"https://mangadex.org/author/{MANGA}", UrlRejection.PAGE_TYPE),
        (f"https://mangadex.org/list/{MANGA}", UrlRejection.PAGE_TYPE),
        ("https://mangadex.org/title/", UrlRejection.INVALID_ID),
        ("https://mangadex.org/title/12345", UrlRejection.LEGACY_ID),
        ("https://mangadex.org/chapter/987654/1", UrlRejection.LEGACY_ID),
        ("https://mangadex.org/title/not-a-uuid", UrlRejection.INVALID_ID),
        (f"https://mangadex.org/title/{MANGA}x", UrlRejection.INVALID_ID),
    ],
)
def test_rejected_urls(text: str, reason: UrlRejection) -> None:
    with pytest.raises(MangaDexUrlError) as excinfo:
        parse_mangadex_url(text)
    assert excinfo.value.reason is reason
    assert str(excinfo.value).startswith("Not a supported MangaDex URL: ")


def test_url_error_is_a_mangadex_error() -> None:
    assert issubclass(MangaDexUrlError, MangaDexError)


def test_every_rejection_has_a_message() -> None:
    for reason in UrlRejection:
        assert str(MangaDexUrlError(reason)).removeprefix("Not a supported MangaDex URL: ")
