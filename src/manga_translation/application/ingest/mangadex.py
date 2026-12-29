"""Build the MangaDex client from application settings (ingestion does not read Settings)."""

from manga_translation.config import Settings
from manga_translation.ingestion.mangadex.client import MangaDexClient
from manga_translation.ingestion.mangadex.config import MangaDexClientConfig


def mangadex_client_config(settings: Settings) -> MangaDexClientConfig:
    return MangaDexClientConfig(
        api_url=settings.mangadex_api_base,
        report_url=settings.mangadex_report_url,
        user_agent=settings.mangadex_user_agent,
        timeout_seconds=settings.mangadex_timeout_seconds,
        requests_per_second=settings.mangadex_requests_per_second,
        at_home_requests_per_minute=settings.mangadex_at_home_requests_per_minute,
        max_retries=settings.mangadex_max_retries,
    )


def create_mangadex_client(settings: Settings) -> MangaDexClient:
    """A client to use as ``async with create_mangadex_client(settings) as client``."""
    return MangaDexClient(mangadex_client_config(settings))
