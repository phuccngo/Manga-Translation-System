"""TC-04..TC-07: MangaDexClient over HTTP mocked with respx, on virtual time.

respx answers every request; an unmocked request fails the test, so the live API is never
called (AC-04). Clock, wall clock and sleep are fake: retries and rate limits run instantly.
"""

from collections.abc import Callable, Iterator
from typing import Any
from uuid import UUID

import httpx
import pytest
import respx

from manga_translation.ingestion.mangadex.client import MangaDexClient
from manga_translation.ingestion.mangadex.config import MangaDexClientConfig
from manga_translation.ingestion.mangadex.errors import (
    MangaDexApiError,
    MangaDexNotFoundError,
    MangaDexPaginationLimitError,
    MangaDexRateLimitedError,
    MangaDexResponseError,
    MangaDexUnavailableError,
)
from manga_translation.ingestion.mangadex.models import AtHomeReport
from tests import mangadex_fixtures

pytestmark = [pytest.mark.integration, pytest.mark.anyio]

API = "https://api.mangadex.org"
REPORT = "https://api.mangadex.network/report"
USER_AGENT = "MangaTranslationSystem-test/0"
MANGA_ID = UUID("9d3d3403-1a87-4737-9803-bc3d99db1424")
CHAPTER_ID = UUID("cf36caad-2c81-455a-96c1-1f0f89b5e3f9")


class FakeTime:
    def __init__(self) -> None:
        self.now = 500.0
        self.wall = 1_800_000_000.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def wall_clock(self) -> float:
        return self.wall

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds
        self.wall += seconds


@pytest.fixture
def fake_time() -> FakeTime:
    return FakeTime()


@pytest.fixture
def mock_api() -> Iterator[respx.MockRouter]:
    with respx.mock(base_url=API, assert_all_called=False) as router:
        yield router


ClientFactory = Callable[..., MangaDexClient]


@pytest.fixture
def make_client(fake_time: FakeTime) -> ClientFactory:
    def factory(**overrides: Any) -> MangaDexClient:
        config = MangaDexClientConfig(user_agent=USER_AGENT, **overrides)
        return MangaDexClient(
            config, clock=fake_time.clock, wall_clock=fake_time.wall_clock, sleep=fake_time.sleep
        )

    return factory


def _json(status: int, name: str | None = None, **kwargs: Any) -> httpx.Response:
    body = mangadex_fixtures.load(name) if name else {"result": "ok"}
    return httpx.Response(status, json=body, **kwargs)


# --------------------------------------------------------------------------- endpoints


async def test_get_manga_sends_user_agent(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    route = mock_api.get(f"/manga/{MANGA_ID}").mock(return_value=_json(200, "manga.json"))
    async with make_client() as client:
        manga = await client.get_manga(MANGA_ID)
    assert manga.id == MANGA_ID
    assert route.calls.last.request.headers["User-Agent"] == USER_AGENT


async def test_get_chapter_requests_groups_and_uploader(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    route = mock_api.get(f"/chapter/{CHAPTER_ID}").mock(
        return_value=_json(200, "chapter_decimal.json")
    )
    async with make_client() as client:
        chapter = await client.get_chapter(CHAPTER_ID)
    assert chapter.chapter == "152.5"
    params = route.calls.last.request.url.params
    assert params.get_list("includes[]") == ["scanlation_group", "user"]


async def test_iter_chapters_walks_every_page(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    pages = {
        str(o): _json(200, f"chapter_list_page_{n}.json") for n, o in ((1, 0), (2, 100), (3, 200))
    }
    route = mock_api.get("/chapter").mock(
        side_effect=lambda request: pages[request.url.params["offset"]]
    )
    async with make_client() as client:
        chapters = [c async for c in client.iter_chapters(MANGA_ID, languages=["en"])]
    assert len(chapters) == 214
    assert [call.request.url.params["offset"] for call in route.calls] == ["0", "100", "200"]
    params = route.calls[0].request.url.params
    assert params["manga"] == str(MANGA_ID)
    assert params.get_list("translatedLanguage[]") == ["en"]
    assert params["includeFuturePublishAt"] == "0"
    assert "includeExternalUrl" not in params  # 1 = only external, 0 = none external
    assert params.get_list("contentRating[]") == ["safe", "suggestive", "erotica", "pornographic"]


async def test_iter_chapters_yields_a_repeated_chapter_once(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    first = mangadex_fixtures.load("chapter_list_page_1.json")
    first["data"], first["limit"], first["total"] = first["data"][:2], 2, 3
    second = mangadex_fixtures.load("chapter_list_page_1.json")
    # The listing moved: the second chapter is returned again with the third.
    second["data"], second["limit"], second["offset"], second["total"] = (
        second["data"][1:3],
        2,
        2,
        3,
    )
    mock_api.get("/chapter").mock(
        side_effect=[httpx.Response(200, json=first), httpx.Response(200, json=second)]
    )
    async with make_client() as client:
        chapters = [c async for c in client.iter_chapters(MANGA_ID, page_size=2)]
    assert len(chapters) == 3
    assert len({c.id for c in chapters}) == 3


async def test_iter_chapters_stops_on_an_empty_page(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    body = mangadex_fixtures.load("chapter_list_page_3.json")
    body["data"], body["offset"], body["total"] = [], 0, 5
    route = mock_api.get("/chapter").mock(return_value=httpx.Response(200, json=body))
    async with make_client() as client:
        chapters = [c async for c in client.iter_chapters(MANGA_ID)]
    assert chapters == []
    assert route.call_count == 1


async def test_listing_over_10000_results_raises_before_yielding(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    body = mangadex_fixtures.load("chapter_list_page_1.json")
    body["total"] = 10_001
    route = mock_api.get("/chapter").mock(return_value=httpx.Response(200, json=body))
    yielded = []
    async with make_client() as client:
        with pytest.raises(MangaDexPaginationLimitError) as excinfo:
            async for chapter in client.iter_chapters(MANGA_ID):
                yielded.append(chapter)
    assert yielded == []
    assert excinfo.value.total == 10_001
    assert route.call_count == 1


@pytest.mark.parametrize(("offset", "limit"), [(9_950, 100), (-1, 10)])
async def test_page_outside_the_result_window_is_not_requested(
    mock_api: respx.MockRouter, make_client: ClientFactory, offset: int, limit: int
) -> None:
    route = mock_api.get("/chapter")
    async with make_client() as client:
        with pytest.raises(MangaDexPaginationLimitError):
            await client.list_chapters(MANGA_ID, offset=offset, limit=limit)
    assert route.call_count == 0


@pytest.mark.parametrize("limit", [0, 101])
async def test_invalid_page_size(make_client: ClientFactory, limit: int) -> None:
    async with make_client() as client:
        with pytest.raises(ValueError, match="limit must be between"):
            await client.list_chapters(MANGA_ID, limit=limit)


async def test_at_home_server_and_quota_pause(
    mock_api: respx.MockRouter, make_client: ClientFactory, fake_time: FakeTime
) -> None:
    reset = fake_time.wall + 30
    headers = {
        "X-RateLimit-Limit": "40",
        "X-RateLimit-Remaining": "0",
        "X-RateLimit-Retry-After": str(int(reset)),
    }
    mock_api.get(f"/at-home/server/{CHAPTER_ID}").mock(
        return_value=_json(200, "at_home_server.json", headers=headers)
    )
    async with make_client() as client:
        server = await client.get_at_home_server(CHAPTER_ID)
        assert server.needs_report
        start = fake_time.now
        await client.get_at_home_server(CHAPTER_ID)
    assert fake_time.now - start >= 30


# --------------------------------------------------------------------------- rate limit


async def test_requests_are_spaced_by_the_global_rate(
    mock_api: respx.MockRouter, make_client: ClientFactory, fake_time: FakeTime
) -> None:
    mock_api.get(f"/manga/{MANGA_ID}").mock(return_value=_json(200, "manga.json"))
    start = fake_time.now
    async with make_client(requests_per_second=5) as client:
        for _ in range(11):
            await client.get_manga(MANGA_ID)
    assert fake_time.now - start == pytest.approx(2.0)


async def test_at_home_requests_are_limited_per_minute(
    mock_api: respx.MockRouter, make_client: ClientFactory, fake_time: FakeTime
) -> None:
    mock_api.get(f"/at-home/server/{CHAPTER_ID}").mock(
        return_value=_json(200, "at_home_server.json")
    )
    start = fake_time.now
    async with make_client(at_home_requests_per_minute=40) as client:
        for _ in range(41):
            await client.get_at_home_server(CHAPTER_ID)
    assert fake_time.now - start == pytest.approx(60.0)


# --------------------------------------------------------------------------- retry


async def test_429_waits_for_retry_after_seconds(
    mock_api: respx.MockRouter, make_client: ClientFactory, fake_time: FakeTime
) -> None:
    route = mock_api.get(f"/manga/{MANGA_ID}").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "7"}),
            _json(200, "manga.json"),
        ]
    )
    start = fake_time.now
    async with make_client() as client:
        await client.get_manga(MANGA_ID)
    assert route.call_count == 2
    assert fake_time.now - start >= 7


async def test_429_waits_until_the_ratelimit_reset_timestamp(
    mock_api: respx.MockRouter, make_client: ClientFactory, fake_time: FakeTime
) -> None:
    reset = str(int(fake_time.wall + 42))
    mock_api.get(f"/manga/{MANGA_ID}").mock(
        side_effect=[
            httpx.Response(429, headers={"X-RateLimit-Retry-After": reset, "Retry-After": "1"}),
            _json(200, "manga.json"),
        ]
    )
    start = fake_time.now
    async with make_client() as client:
        await client.get_manga(MANGA_ID)
    assert fake_time.now - start == pytest.approx(42.2)


async def test_429_every_time_raises_after_the_retry_budget(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    route = mock_api.get(f"/manga/{MANGA_ID}").mock(
        return_value=httpx.Response(429, json={"result": "error", "errors": [{"detail": "slow"}]})
    )
    async with make_client(max_retries=2) as client:
        with pytest.raises(MangaDexRateLimitedError, match="HTTP 429: slow"):
            await client.get_manga(MANGA_ID)
    assert route.call_count == 3


async def test_5xx_is_retried_with_exponential_backoff(
    mock_api: respx.MockRouter, make_client: ClientFactory, fake_time: FakeTime
) -> None:
    route = mock_api.get(f"/manga/{MANGA_ID}").mock(
        side_effect=[httpx.Response(500), httpx.Response(503), _json(200, "manga.json")]
    )
    start = fake_time.now
    async with make_client(backoff_base_seconds=1) as client:
        await client.get_manga(MANGA_ID)
    assert route.call_count == 3
    # 1 s then 2 s of backoff, each followed by one token interval (0.2 s).
    assert fake_time.now - start == pytest.approx(3.4)


async def test_backoff_is_capped(
    mock_api: respx.MockRouter, make_client: ClientFactory, fake_time: FakeTime
) -> None:
    mock_api.get(f"/manga/{MANGA_ID}").mock(
        side_effect=[httpx.Response(502)] * 3 + [_json(200, "manga.json")]
    )
    start = fake_time.now
    async with make_client(backoff_base_seconds=10, backoff_max_seconds=15) as client:
        await client.get_manga(MANGA_ID)
    assert fake_time.now - start == pytest.approx(10 + 15 + 15 + 0.6)


async def test_5xx_every_time_raises_api_error(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    route = mock_api.get(f"/manga/{MANGA_ID}").mock(return_value=httpx.Response(503))
    async with make_client(max_retries=1) as client:
        with pytest.raises(MangaDexApiError) as excinfo:
            await client.get_manga(MANGA_ID)
    assert excinfo.value.status == 503
    assert route.call_count == 2


async def test_timeouts_are_retried(mock_api: respx.MockRouter, make_client: ClientFactory) -> None:
    route = mock_api.get(f"/manga/{MANGA_ID}").mock(
        side_effect=[httpx.ConnectTimeout("t"), httpx.ReadTimeout("t"), _json(200, "manga.json")]
    )
    async with make_client() as client:
        await client.get_manga(MANGA_ID)
    assert route.call_count == 3


async def test_no_response_raises_unavailable(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    route = mock_api.get(f"/manga/{MANGA_ID}").mock(side_effect=httpx.ConnectError("down"))
    async with make_client(max_retries=2) as client:
        with pytest.raises(MangaDexUnavailableError, match="after 3 attempts") as excinfo:
            await client.get_manga(MANGA_ID)
    assert excinfo.value.attempts == 3
    assert route.call_count == 3


@pytest.mark.parametrize("status", [400, 401, 403, 409])
async def test_other_4xx_fail_at_once(
    mock_api: respx.MockRouter, make_client: ClientFactory, status: int
) -> None:
    route = mock_api.get("/chapter").mock(return_value=_json(status, "error_result_window.json"))
    async with make_client() as client:
        with pytest.raises(MangaDexApiError, match="Result window is too large") as excinfo:
            await client.list_chapters(MANGA_ID)
    assert excinfo.value.status == status
    assert route.call_count == 1


async def test_404_raises_not_found(mock_api: respx.MockRouter, make_client: ClientFactory) -> None:
    mock_api.get(f"/manga/{MANGA_ID}").mock(return_value=_json(404, "error_not_found.json"))
    async with make_client() as client:
        with pytest.raises(MangaDexNotFoundError, match="not found"):
            await client.get_manga(MANGA_ID)


async def test_redirect_is_an_error(mock_api: respx.MockRouter, make_client: ClientFactory) -> None:
    mock_api.get(f"/manga/{MANGA_ID}").mock(
        return_value=httpx.Response(301, headers={"Location": "https://example.org/"})
    )
    async with make_client() as client:
        with pytest.raises(MangaDexApiError) as excinfo:
            await client.get_manga(MANGA_ID)
    assert excinfo.value.status == 301
    assert excinfo.value.details == []


async def test_error_result_in_a_200_response(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    mock_api.get(f"/manga/{MANGA_ID}").mock(
        return_value=httpx.Response(
            200, json={"result": "error", "errors": [{"title": "odd", "detail": None}, "x"]}
        )
    )
    async with make_client() as client:
        with pytest.raises(MangaDexApiError, match="HTTP 200: odd"):
            await client.get_manga(MANGA_ID)


async def test_error_result_without_details(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    mock_api.get(f"/manga/{MANGA_ID}").mock(
        return_value=httpx.Response(200, json={"result": "error", "errors": "oops"})
    )
    async with make_client() as client:
        with pytest.raises(MangaDexApiError, match="no detail"):
            await client.get_manga(MANGA_ID)


async def test_invalid_json_raises_response_error(
    mock_api: respx.MockRouter, make_client: ClientFactory
) -> None:
    mock_api.get(f"/manga/{MANGA_ID}").mock(return_value=httpx.Response(200, text="<html>"))
    async with make_client() as client:
        with pytest.raises(MangaDexResponseError, match="invalid JSON"):
            await client.get_manga(MANGA_ID)


async def test_unparsable_rate_limit_headers_fall_back_to_backoff(
    mock_api: respx.MockRouter, make_client: ClientFactory, fake_time: FakeTime
) -> None:
    mock_api.get(f"/manga/{MANGA_ID}").mock(
        side_effect=[
            httpx.Response(
                429,
                text="busy",
                headers={
                    "Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT",
                    "X-RateLimit-Remaining": "x",
                    "X-RateLimit-Retry-After": "inf",
                },
            ),
            _json(200, "manga.json"),
        ]
    )
    start = fake_time.now
    async with make_client(backoff_base_seconds=3) as client:
        await client.get_manga(MANGA_ID)
    assert fake_time.now - start == pytest.approx(3.2)


# --------------------------------------------------------------------------- report


def _report(url: str) -> AtHomeReport:
    return AtHomeReport(url=url, success=True, cached=False, bytes=1234, duration=56)


async def test_report_is_posted_for_mangadex_at_home_servers(make_client: ClientFactory) -> None:
    with respx.mock() as router:
        route = router.post(REPORT).mock(return_value=httpx.Response(200, json={"result": "ok"}))
        async with make_client() as client:
            sent = await client.report_at_home(_report("https://abc.mangadex.network/data/h/1.png"))
    assert sent
    request = route.calls.last.request
    assert request.headers["Content-Type"] == "application/json"
    assert request.headers["User-Agent"] == USER_AGENT
    assert request.read() == (
        b'{"url":"https://abc.mangadex.network/data/h/1.png","success":true,'
        b'"cached":false,"bytes":1234,"duration":56}'
    )


async def test_report_is_skipped_for_mangadex_org(make_client: ClientFactory) -> None:
    with respx.mock(assert_all_called=False) as router:
        route = router.post(REPORT)
        async with make_client() as client:
            sent = await client.report_at_home(_report("https://uploads.mangadex.org/data/h/1.png"))
    assert not sent
    assert route.call_count == 0


@pytest.mark.parametrize(
    "outcome", [httpx.Response(500), httpx.ConnectError("down")], ids=["http-500", "no-connection"]
)
async def test_failed_report_returns_false(
    make_client: ClientFactory, outcome: httpx.Response | Exception
) -> None:
    with respx.mock() as router:
        route = router.post(REPORT)
        if isinstance(outcome, Exception):
            route.mock(side_effect=outcome)
        else:
            route.mock(return_value=outcome)
        async with make_client() as client:
            sent = await client.report_at_home(_report("https://abc.mangadex.network/data/h/1.png"))
    assert not sent
    assert route.call_count == 1
