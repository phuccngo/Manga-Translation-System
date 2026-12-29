"""Application settings loaded from environment variables and ``.env``.

Infrastructure-level module, kept at the package root for now; its long-term
home is decided together with the job engine (see specs/handoff/ISSUE-5.md).
"""

from pydantic import PostgresDsn
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Field names map to upper-case environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: PostgresDsn
    """Main database for the application, as the least-privilege role (DML only), e.g.
    ``postgresql+psycopg://mts_runtime:pass@127.0.0.1:5432/manga_translation``."""

    test_database_url: PostgresDsn | None = None
    """Database used by integration tests (application role); never the main database."""

    migration_database_url: PostgresDsn | None = None
    """Main database as the owner role that runs Alembic. Required only for migrations."""

    test_migration_database_url: PostgresDsn | None = None
    """Test database as the owner role; integration tests migrate it with this URL."""

    # MangaDex client (Issue #12). Defaults match ``MangaDexClientConfig``; ``application``
    # builds that config from these fields (ingestion does not read Settings).
    mangadex_api_base: str = "https://api.mangadex.org"
    mangadex_report_url: str = "https://api.mangadex.network/report"
    mangadex_user_agent: str = "MangaTranslationSystem/0.1 (local; non-commercial)"
    """MangaDex requires a real User-Agent. Keep it generic: no personal data."""
    mangadex_timeout_seconds: float = 30.0
    mangadex_requests_per_second: float = 5.0
    mangadex_at_home_requests_per_minute: float = 40.0
    mangadex_max_retries: int = 3
