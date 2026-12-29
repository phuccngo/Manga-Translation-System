"""TC-02 / TC-03: Settings read DATABASE_URL from the environment and require it.

Issue #6: the migration URLs are optional and read the same way.
"""

from pathlib import Path

import pytest
from pydantic import ValidationError

from manga_translation.config import Settings
from manga_translation.ingestion.mangadex.config import MangaDexClientConfig

pytestmark = pytest.mark.unit

MAIN_URL = "postgresql+psycopg://user:secret@localhost:5432/manga_translation"
TEST_URL = "postgresql+psycopg://user:secret@localhost:5432/manga_translation_test"
MIGRATION_URL = "postgresql+psycopg://owner:secret@localhost:5432/manga_translation"
TEST_MIGRATION_URL = "postgresql+psycopg://owner:secret@localhost:5432/manga_translation_test"
URL_VARIABLES = (
    "DATABASE_URL",
    "TEST_DATABASE_URL",
    "MIGRATION_DATABASE_URL",
    "TEST_MIGRATION_DATABASE_URL",
)

MANGADEX_VARIABLES = (
    "MANGADEX_API_BASE",
    "MANGADEX_REPORT_URL",
    "MANGADEX_USER_AGENT",
    "MANGADEX_TIMEOUT_SECONDS",
    "MANGADEX_REQUESTS_PER_SECOND",
    "MANGADEX_AT_HOME_REQUESTS_PER_MINUTE",
    "MANGADEX_MAX_RETRIES",
)


@pytest.fixture(autouse=True)
def _isolated_env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ignore the developer's real environment and .env file."""
    for name in URL_VARIABLES + MANGADEX_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


def test_missing_database_url_raises_validation_error() -> None:
    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    errors = exc_info.value.errors()
    assert [(e["loc"], e["type"]) for e in errors] == [(("database_url",), "missing")]


def test_reads_database_url_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", MAIN_URL)

    settings = Settings(_env_file=None)

    assert str(settings.database_url) == MAIN_URL
    assert settings.test_database_url is None
    assert settings.migration_database_url is None
    assert settings.test_migration_database_url is None


def test_reads_optional_test_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", MAIN_URL)
    monkeypatch.setenv("TEST_DATABASE_URL", TEST_URL)

    settings = Settings(_env_file=None)

    assert str(settings.test_database_url) == TEST_URL


def test_reads_optional_migration_database_urls(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", MAIN_URL)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", MIGRATION_URL)
    monkeypatch.setenv("TEST_MIGRATION_DATABASE_URL", TEST_MIGRATION_URL)

    settings = Settings(_env_file=None)

    assert str(settings.migration_database_url) == MIGRATION_URL
    assert str(settings.test_migration_database_url) == TEST_MIGRATION_URL


def test_rejects_non_postgres_migration_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", MAIN_URL)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", "sqlite:///local.db")

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert [e["loc"] for e in exc_info.value.errors()] == [("migration_database_url",)]


def test_reads_dotenv_file(tmp_path: Path) -> None:
    env_file = tmp_path / "custom.env"
    env_file.write_text(f"DATABASE_URL={MAIN_URL}\nUNRELATED_KEY=ignored\n", encoding="utf-8")

    settings = Settings(_env_file=env_file)

    assert str(settings.database_url) == MAIN_URL


def test_rejects_non_postgres_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "sqlite:///local.db")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_mangadex_defaults_match_the_client_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", MAIN_URL)
    settings = Settings(_env_file=None)
    client = MangaDexClientConfig()

    assert settings.mangadex_api_base == client.api_url
    assert settings.mangadex_report_url == client.report_url
    assert settings.mangadex_user_agent == client.user_agent
    assert settings.mangadex_timeout_seconds == client.timeout_seconds
    assert settings.mangadex_requests_per_second == client.requests_per_second
    assert settings.mangadex_at_home_requests_per_minute == client.at_home_requests_per_minute
    assert settings.mangadex_max_retries == client.max_retries


def test_reads_mangadex_settings_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", MAIN_URL)
    monkeypatch.setenv("MANGADEX_USER_AGENT", "Custom/1.0")
    monkeypatch.setenv("MANGADEX_REQUESTS_PER_SECOND", "2.5")
    monkeypatch.setenv("MANGADEX_MAX_RETRIES", "1")

    settings = Settings(_env_file=None)

    assert settings.mangadex_user_agent == "Custom/1.0"
    assert settings.mangadex_requests_per_second == 2.5
    assert settings.mangadex_max_retries == 1
