"""Settings of the MangaDex client.

The client takes this dataclass instead of reading ``manga_translation.config.Settings``,
so ``ingestion`` does not depend on how configuration is loaded; ``application`` builds it
from ``Settings`` (fields ``mangadex_*``).
"""

from dataclasses import dataclass

DEFAULT_API_URL = "https://api.mangadex.org"
DEFAULT_REPORT_URL = "https://api.mangadex.network/report"
DEFAULT_USER_AGENT = "MangaTranslationSystem/0.1 (local; non-commercial)"
"""MangaDex requires a real, non-spoofed User-Agent. Keep it generic: no personal data."""

MAX_RESULT_WINDOW = 10_000
"""MangaDex rejects listings where ``offset + limit > 10000`` (verified 2026-12-29)."""

MAX_PAGE_SIZE = 100
"""Largest ``limit`` accepted by most MangaDex listing endpoints."""


@dataclass(frozen=True, slots=True)
class MangaDexClientConfig:
    api_url: str = DEFAULT_API_URL
    report_url: str = DEFAULT_REPORT_URL
    user_agent: str = DEFAULT_USER_AGENT
    timeout_seconds: float = 30.0
    requests_per_second: float = 5.0
    """Global API limit, about 5 requests per second per IP address."""
    at_home_requests_per_minute: float = 40.0
    """Limit of ``GET /at-home/server/{id}`` (header ``x-ratelimit-limit: 40``)."""
    max_retries: int = 3
    """Retries after the first attempt, for HTTP 429, HTTP 5xx, timeouts and connection errors."""
    backoff_base_seconds: float = 1.0
    backoff_max_seconds: float = 60.0

    def __post_init__(self) -> None:
        if not self.user_agent.strip():
            raise ValueError("user_agent must not be empty: MangaDex requires a User-Agent")
        if self.requests_per_second <= 0 or self.at_home_requests_per_minute <= 0:
            raise ValueError("rate limits must be positive")
        if self.max_retries < 0:
            raise ValueError("max_retries must not be negative")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
