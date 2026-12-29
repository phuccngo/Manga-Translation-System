"""Async MangaDex API client with rate limiting and bounded retry.

Rules (docs/ARCHITECTURE.md section 4, CLAUDE.md invariant 10):

- Every request sends the configured User-Agent (MangaDex requires a real one).
- Every request to the API waits for the global bucket (about 5 requests per second);
  ``/at-home/server`` also waits for its own bucket (40 per minute).
- HTTP 429, HTTP 5xx, timeouts and connection errors are retried at most ``max_retries``
  times. The wait honours ``X-RateLimit-Retry-After`` (UNIX timestamp) or ``Retry-After``
  (seconds), else exponential backoff. Other 4xx fail at once.
- When ``X-RateLimit-Remaining`` reaches 0 the bucket pauses until the quota resets.
- Listings never go past ``offset + limit <= 10000``: a larger listing raises
  ``MangaDexPaginationLimitError`` before any page is returned.
"""

import asyncio
import logging
import math
import time
from collections.abc import AsyncIterator, Iterable, Mapping, Sequence
from types import TracebackType
from typing import Any, Self
from uuid import UUID

import httpx

from manga_translation.ingestion.mangadex.config import (
    MAX_PAGE_SIZE,
    MAX_RESULT_WINDOW,
    MangaDexClientConfig,
)
from manga_translation.ingestion.mangadex.errors import (
    MangaDexApiError,
    MangaDexNotFoundError,
    MangaDexPaginationLimitError,
    MangaDexRateLimitedError,
    MangaDexResponseError,
    MangaDexUnavailableError,
)
from manga_translation.ingestion.mangadex.models import (
    AtHomeReport,
    AtHomeServer,
    Chapter,
    ChapterList,
    Manga,
    is_mangadex_org_url,
    parse_at_home,
    parse_chapter,
    parse_chapter_list,
    parse_manga,
)
from manga_translation.ingestion.mangadex.rate_limit import Clock, Sleep, TokenBucket

logger = logging.getLogger(__name__)

CONTENT_RATINGS = ("safe", "suggestive", "erotica", "pornographic")
"""``GET /chapter`` hides pornographic chapters unless asked; the user chose the manga, so
every rating is listed."""

_CHAPTER_INCLUDES = ("scanlation_group", "user")

Params = Mapping[str, str | int | Sequence[str]]


class MangaDexClient:
    """Use as ``async with MangaDexClient(config) as client: ...``."""

    def __init__(
        self,
        config: MangaDexClientConfig | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        clock: Clock = time.monotonic,
        wall_clock: Clock = time.time,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self._config = config or MangaDexClientConfig()
        self._wall_clock = wall_clock
        # Capacity 1: requests are spaced evenly, never sent in bursts.
        self._api_bucket = TokenBucket(
            self._config.requests_per_second, 1, clock=clock, sleep=sleep
        )
        self._at_home_bucket = TokenBucket(
            self._config.at_home_requests_per_minute / 60, 1, clock=clock, sleep=sleep
        )
        self._http = httpx.AsyncClient(
            base_url=self._config.api_url,
            headers={"User-Agent": self._config.user_agent},
            timeout=self._config.timeout_seconds,
            transport=transport,
            follow_redirects=False,
        )

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    # ----------------------------------------------------------------------- endpoints

    async def get_manga(self, manga_id: UUID) -> Manga:
        """``GET /manga/{id}``. Raises ``MangaDexNotFoundError`` if it does not exist."""
        return parse_manga(await self._get_json(f"/manga/{manga_id}"))

    async def get_chapter(self, chapter_id: UUID) -> Chapter:
        """``GET /chapter/{id}`` with scanlation groups and uploader."""
        body = await self._get_json(
            f"/chapter/{chapter_id}", params={"includes[]": list(_CHAPTER_INCLUDES)}
        )
        return parse_chapter(body)

    async def list_chapters(
        self,
        manga_id: UUID,
        *,
        languages: Iterable[str] = (),
        offset: int = 0,
        limit: int = MAX_PAGE_SIZE,
    ) -> ChapterList:
        """One page of ``GET /chapter`` for a manga, ordered by chapter number then creation.

        Released chapters only. External chapters (``externalUrl``) are included because
        ``includeExternalUrl`` is not sent: ``includeExternalUrl=1`` returns *only* external
        chapters and ``0`` excludes them (verified 2026-12-29).
        """
        if not 1 <= limit <= MAX_PAGE_SIZE:
            raise ValueError(f"limit must be between 1 and {MAX_PAGE_SIZE}, got {limit}")
        if offset < 0 or offset + limit > MAX_RESULT_WINDOW:
            raise MangaDexPaginationLimitError("/chapter", offset + limit, MAX_RESULT_WINDOW)
        params: dict[str, str | int | Sequence[str]] = {
            "manga": str(manga_id),
            "limit": limit,
            "offset": offset,
            "includes[]": list(_CHAPTER_INCLUDES),
            "contentRating[]": list(CONTENT_RATINGS),
            "includeFuturePublishAt": 0,
            "order[chapter]": "asc",
            "order[createdAt]": "asc",
        }
        langs = list(languages)
        if langs:
            params["translatedLanguage[]"] = langs
        return parse_chapter_list(await self._get_json("/chapter", params=params))

    async def iter_chapters(
        self,
        manga_id: UUID,
        *,
        languages: Iterable[str] = (),
        page_size: int = MAX_PAGE_SIZE,
    ) -> AsyncIterator[Chapter]:
        """Every released chapter of a manga, page by page.

        Raises ``MangaDexPaginationLimitError`` on the first page when the listing has more
        than 10000 results, so nothing is returned truncated. A chapter repeated across
        pages (the listing moved between requests) is yielded once.
        """
        langs = list(languages)
        offset = 0
        seen: set[UUID] = set()
        while True:
            page = await self.list_chapters(
                manga_id, languages=langs, offset=offset, limit=page_size
            )
            if page.total > MAX_RESULT_WINDOW:
                raise MangaDexPaginationLimitError("/chapter", page.total, MAX_RESULT_WINDOW)
            for chapter in page.chapters:
                if chapter.id not in seen:
                    seen.add(chapter.id)
                    yield chapter
            offset += len(page.chapters)
            if not page.chapters or offset >= page.total:
                return

    async def get_at_home_server(self, chapter_id: UUID) -> AtHomeServer:
        """``GET /at-home/server/{chapterId}``: image server and file names of a chapter.

        The base URL is valid for a limited time; request a new one when it fails.
        """
        body = await self._get_json(
            f"/at-home/server/{chapter_id}", extra_bucket=self._at_home_bucket
        )
        return parse_at_home(body)

    async def report_at_home(self, report: AtHomeReport) -> bool:
        """Report one image retrieval to MangaDex@Home (success or failure).

        Skipped for images served by mangadex.org, as MangaDex asks. Best effort: a failed
        report is logged and returns False; it never fails the download. Returns True when
        MangaDex accepted the report.
        """
        if is_mangadex_org_url(report.url):
            return False
        try:
            response = await self._http.post(
                self._config.report_url, json=report.model_dump(mode="json")
            )
        except httpx.TransportError as exc:
            logger.warning("mangadex at-home report failed", extra={"error": type(exc).__name__})
            return False
        if response.is_success:
            return True
        logger.warning("mangadex at-home report rejected", extra={"status": response.status_code})
        return False

    # ----------------------------------------------------------------------- HTTP core

    async def _get_json(
        self,
        path: str,
        *,
        params: Params | None = None,
        extra_bucket: TokenBucket | None = None,
    ) -> Any:
        response = await self._send("GET", path, params=params, extra_bucket=extra_bucket)
        try:
            body = response.json()
        except ValueError as exc:
            raise MangaDexResponseError(f"MangaDex GET {path} returned invalid JSON") from exc
        if isinstance(body, dict) and body.get("result") == "error":
            raise MangaDexApiError("GET", path, response.status_code, _error_details(body))
        return body

    async def _send(
        self,
        method: str,
        path: str,
        *,
        params: Params | None,
        extra_bucket: TokenBucket | None,
    ) -> httpx.Response:
        buckets = [self._api_bucket] if extra_bucket is None else [self._api_bucket, extra_bucket]
        attempts = self._config.max_retries + 1
        for attempt in range(1, attempts + 1):
            for bucket in buckets:
                await bucket.acquire()
            try:
                response = await self._http.request(method, path, params=params)
            except httpx.TransportError as exc:
                if attempt == attempts:
                    raise MangaDexUnavailableError(
                        method, path, attempts, type(exc).__name__
                    ) from exc
                self._wait_before_retry(buckets, attempt, None, method, path, type(exc).__name__)
                continue

            self._apply_rate_limit_headers(response, buckets[-1])
            status = response.status_code
            if status == 429 or status >= 500:
                if attempt == attempts:
                    error = MangaDexRateLimitedError if status == 429 else MangaDexApiError
                    raise error(method, path, status, _response_details(response))
                self._wait_before_retry(
                    buckets, attempt, self._server_wait(response), method, path, f"HTTP {status}"
                )
                continue
            if status == 404:
                raise MangaDexNotFoundError(method, path, status, _response_details(response))
            if not response.is_success:
                raise MangaDexApiError(method, path, status, _response_details(response))
            return response
        raise AssertionError("unreachable: the retry loop always returns or raises")

    def _wait_before_retry(
        self,
        buckets: list[TokenBucket],
        attempt: int,
        server_wait: float | None,
        method: str,
        path: str,
        reason: str,
    ) -> None:
        if server_wait is not None:
            delay = server_wait
        else:
            delay = min(
                self._config.backoff_base_seconds * 2 ** (attempt - 1),
                self._config.backoff_max_seconds,
            )
        logger.warning(
            "mangadex request retry",
            extra={
                "method": method,
                "path": path,
                "reason": reason,
                "attempt": attempt,
                "delay_seconds": round(delay, 3),
            },
        )
        for bucket in buckets:
            bucket.pause(delay)

    def _server_wait(self, response: httpx.Response) -> float | None:
        """Seconds the server asks to wait, from the rate limit headers, if any."""
        reset = _float_header(response, "X-RateLimit-Retry-After")
        if reset is not None:
            return max(0.0, reset - self._wall_clock())
        return _float_header(response, "Retry-After")

    def _apply_rate_limit_headers(self, response: httpx.Response, bucket: TokenBucket) -> None:
        remaining = _float_header(response, "X-RateLimit-Remaining")
        if remaining is not None and remaining <= 0:
            wait = self._server_wait(response)
            if wait:
                logger.info(
                    "mangadex rate limit quota used up",
                    extra={"path": response.request.url.path, "delay_seconds": round(wait, 3)},
                )
                bucket.pause(wait)


def _float_header(response: httpx.Response, name: str) -> float | None:
    """A numeric header, or None if absent or not a finite number (``inf`` would pause forever)."""
    value = response.headers.get(name)
    if value is None:
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def _error_details(body: Mapping[str, Any]) -> list[str]:
    errors = body.get("errors")
    if not isinstance(errors, list):
        return []
    details: list[str] = []
    for error in errors:
        if isinstance(error, dict):
            text = error.get("detail") or error.get("title")
            if text:
                details.append(str(text))
    return details


def _response_details(response: httpx.Response) -> list[str]:
    try:
        body = response.json()
    except ValueError:
        return []
    return _error_details(body) if isinstance(body, dict) else []
