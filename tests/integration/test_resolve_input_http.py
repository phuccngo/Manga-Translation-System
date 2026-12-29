"""TC-05: resolve_input through the real MangaDexClient, HTTP mocked with respx."""

from uuid import UUID

import httpx
import pytest
import respx

from manga_translation.application.ingest.resolve import (
    ChapterNotFoundError,
    ResolvedChapter,
    resolve_input,
)
from manga_translation.ingestion.mangadex.client import MangaDexClient
from manga_translation.ingestion.mangadex.config import MangaDexClientConfig
from tests import mangadex_fixtures

pytestmark = [pytest.mark.integration, pytest.mark.anyio]

API = "https://api.mangadex.org"
MANGA_ID = UUID("9d3d3403-1a87-4737-9803-bc3d99db1424")
CHAPTER_ID = UUID("cf36caad-2c81-455a-96c1-1f0f89b5e3f9")


async def _no_sleep(seconds: float) -> None:
    return None


def _client() -> MangaDexClient:
    config = MangaDexClientConfig(user_agent="MangaTranslationSystem-test/0", max_retries=0)
    return MangaDexClient(config, sleep=_no_sleep)


async def test_chapter_url_reads_chapter_then_manga() -> None:
    with respx.mock(base_url=API) as router:
        chapter = router.get(f"/chapter/{CHAPTER_ID}").mock(
            return_value=httpx.Response(200, json=mangadex_fixtures.load("chapter_decimal.json"))
        )
        manga = router.get(f"/manga/{MANGA_ID}").mock(
            return_value=httpx.Response(200, json=mangadex_fixtures.load("manga.json"))
        )
        async with _client() as client:
            result = await resolve_input(f"https://mangadex.org/chapter/{CHAPTER_ID}/1", client)
    assert isinstance(result, ResolvedChapter)
    assert result.manga.title == "Ki ni Natteru Hito ga Otoko ja Nakatta"
    assert result.number == "152.5"
    assert chapter.call_count == 1
    assert manga.call_count == 1
    for route in (chapter, manga):
        agent = route.calls.last.request.headers["User-Agent"]
        assert agent == "MangaTranslationSystem-test/0"


async def test_missing_chapter() -> None:
    with respx.mock(base_url=API) as router:
        router.get(f"/chapter/{CHAPTER_ID}").mock(
            return_value=httpx.Response(404, json=mangadex_fixtures.load("error_not_found.json"))
        )
        async with _client() as client:
            with pytest.raises(ChapterNotFoundError):
                await resolve_input(f"mangadex.org/chapter/{CHAPTER_ID}", client)
