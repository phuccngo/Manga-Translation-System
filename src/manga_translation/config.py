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
    """Main database, e.g. ``postgresql+psycopg://user:pass@localhost:5432/manga_translation``."""

    test_database_url: PostgresDsn | None = None
    """Database used by integration tests; never the main database."""
