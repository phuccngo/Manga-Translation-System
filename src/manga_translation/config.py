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
