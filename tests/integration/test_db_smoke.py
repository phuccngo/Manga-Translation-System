"""TC-04 / TC-05: Alembic baseline and a round trip against the test database.

Requires PostgreSQL from ``docker compose up -d --wait``. When the database is not
reachable these tests FAIL with an explanation; they are never skipped (OVR-15).
The checks live in the test bodies (not fixtures) so the outcome is FAILED, not ERROR.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, make_url, text
from sqlalchemy.exc import OperationalError

from manga_translation.config import Settings
from manga_translation.db import create_db_engine

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[2]
START_HINT = "Start PostgreSQL with `docker compose up -d --wait` (see docs/TESTING.md, section 3)."


def _test_database_url() -> str:
    settings = Settings()  # values come from env / .env
    if settings.test_database_url is None:
        pytest.fail("TEST_DATABASE_URL is not set (copy .env.example to .env).", pytrace=False)
    url = str(settings.test_database_url)
    if make_url(url).database == make_url(str(settings.database_url)).database:
        pytest.fail(
            "TEST_DATABASE_URL must point to a different database than DATABASE_URL.",
            pytrace=False,
        )
    return url


@contextmanager
def _reachable_engine(url: str) -> Iterator[Engine]:
    """Yield an engine for ``url``; fail the test clearly if the server is unreachable."""
    engine = create_db_engine(url)
    try:
        driver_error: str | None = None
        try:
            with engine.connect():
                pass
        except OperationalError as exc:
            driver_error = str(exc.orig).strip()
        if driver_error is not None:
            # Fail outside the except block so the report is not buried in a chained traceback.
            safe_url = make_url(url).render_as_string(hide_password=True)
            pytest.fail(
                f"Cannot connect to the test database at {safe_url}.\n{START_HINT}\n"
                f"Driver error:\n{driver_error}",
                pytrace=False,
            )
        yield engine
    finally:
        engine.dispose()


def _upgrade_head(url: str) -> None:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.attributes["db_url"] = url
    config.attributes["configure_logger"] = False
    command.upgrade(config, "head")


def test_alembic_upgrade_head_reaches_baseline() -> None:
    url = _test_database_url()
    with _reachable_engine(url) as engine:
        _upgrade_head(url)
        _upgrade_head(url)  # idempotent: a second run is a no-op

        with engine.connect() as connection:
            version = connection.execute(
                text("SELECT version_num FROM alembic_version"),
            ).scalar_one()

    assert version == "0001_baseline"


def test_select_one() -> None:
    url = _test_database_url()
    with _reachable_engine(url) as engine, engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar_one() == 1
