"""Database integration tests against the test database.

- TC-04 / TC-05 (Issue #5): Alembic baseline and a round trip; FAIL clearly when the
  database is not reachable.
- Issue #6: migrations run as the owner role (``TEST_MIGRATION_DATABASE_URL``); the
  application role (``TEST_DATABASE_URL``) is least privilege (AC-01) and has DML, but no
  DDL, on tables the owner creates. Misconfiguration FAILS with a hint (AC-03).

Requires PostgreSQL from ``docker compose up -d --wait``. These tests are never skipped
(OVR-15). The checks live in the test bodies (not fixtures) so the outcome is FAILED, not
ERROR. Passwords are never printed.
"""

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, Connection, Engine, make_url, text
from sqlalchemy.exc import OperationalError, ProgrammingError

from manga_translation.config import Settings
from manga_translation.db import create_db_engine

pytestmark = pytest.mark.integration

REPO_ROOT = Path(__file__).resolve().parents[2]
START_HINT = "Start PostgreSQL with `docker compose up -d --wait` (see docs/TESTING.md, section 3)."
ROLE_HINT = (
    "Create or repair the roles with "
    "`docker compose exec postgres bash /docker-entrypoint-initdb.d/02-roles.sh` and check the "
    "database URLs in .env against .env.example (docs/DEVELOPMENT.md, section 5)."
)
INSUFFICIENT_PRIVILEGE = "42501"
FORBIDDEN_ROLE_ATTRIBUTES = (
    "rolsuper",
    "rolcreatedb",
    "rolcreaterole",
    "rolreplication",
    "rolbypassrls",
)


@dataclass(frozen=True)
class DbUrls:
    """Test database URLs: the application role and the migration (owner) role."""

    app: str
    migration: str


def _safe(url: URL) -> str:
    return url.render_as_string(hide_password=True)


def _test_urls() -> DbUrls:
    settings = Settings()  # values come from env / .env
    if settings.test_database_url is None:
        pytest.fail("TEST_DATABASE_URL is not set (copy .env.example to .env).", pytrace=False)
    if settings.test_migration_database_url is None:
        pytest.fail(
            "TEST_MIGRATION_DATABASE_URL is not set: integration tests migrate the test database "
            "as the owner role (see .env.example).",
            pytrace=False,
        )
    app = make_url(str(settings.test_database_url))
    migration = make_url(str(settings.test_migration_database_url))
    if app.database == make_url(str(settings.database_url)).database:
        pytest.fail(
            "TEST_DATABASE_URL must point to a different database than DATABASE_URL.",
            pytrace=False,
        )
    if migration.database != app.database:
        pytest.fail(
            f"TEST_MIGRATION_DATABASE_URL ({_safe(migration)}) must point to the same database "
            f"as TEST_DATABASE_URL ({_safe(app)}).",
            pytrace=False,
        )
    if migration.username == app.username:
        pytest.fail(
            f"TEST_DATABASE_URL and TEST_MIGRATION_DATABASE_URL both use role {app.username!r}: "
            f"the application must not connect as the migration role.\n{ROLE_HINT}",
            pytrace=False,
        )
    return DbUrls(
        app=app.render_as_string(hide_password=False),
        migration=migration.render_as_string(hide_password=False),
    )


@contextmanager
def _reachable_engine(url: str) -> Iterator[Engine]:
    """Yield an engine for ``url``; fail the test clearly if it cannot connect."""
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
            pytest.fail(
                f"Cannot connect to the test database at {_safe(make_url(url))}.\n{START_HINT}\n"
                f"If the server is running, check the role and password ({ROLE_HINT})\n"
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


def _role_problems(connection: Connection, attributes: tuple[str, ...]) -> list[str]:
    """Return the forbidden attributes the current role has, plus database ownership."""
    row = connection.execute(
        text(f"SELECT {', '.join(attributes)} FROM pg_roles WHERE rolname = current_user"),
    ).one()
    problems = [name for name, value in zip(attributes, row, strict=True) if value]
    owns_database = connection.execute(
        text(
            "SELECT datdba = (SELECT oid FROM pg_roles WHERE rolname = current_user) "
            "FROM pg_database WHERE datname = current_database()"
        ),
    ).scalar_one()
    if owns_database:
        problems.append("owns the database")
    return problems


def _sqlstate(exc: ProgrammingError) -> str | None:
    sqlstate = getattr(exc.orig, "sqlstate", None)
    return sqlstate if isinstance(sqlstate, str) else None


def test_alembic_upgrade_head_reaches_baseline() -> None:
    urls = _test_urls()
    with _reachable_engine(urls.migration), _reachable_engine(urls.app) as app_engine:
        _upgrade_head(urls.migration)
        _upgrade_head(urls.migration)  # idempotent: a second run is a no-op

        with app_engine.connect() as connection:
            version = connection.execute(
                text("SELECT version_num FROM alembic_version"),
            ).scalar_one()

    assert version == "0001_baseline"


def test_select_one() -> None:
    urls = _test_urls()
    with _reachable_engine(urls.app) as engine, engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar_one() == 1


def test_application_role_is_least_privilege() -> None:
    """AC-01: no SUPERUSER/CREATEDB/CREATEROLE/REPLICATION/BYPASSRLS, not the owner."""
    urls = _test_urls()
    with _reachable_engine(urls.app) as engine, engine.connect() as connection:
        problems = _role_problems(connection, FORBIDDEN_ROLE_ATTRIBUTES)
    if problems:
        pytest.fail(
            f"TEST_DATABASE_URL role {make_url(urls.app).username!r} is not least privilege: "
            f"{', '.join(problems)}.\n{ROLE_HINT}",
            pytrace=False,
        )


def test_migration_role_is_not_superuser() -> None:
    urls = _test_urls()
    with _reachable_engine(urls.migration) as engine, engine.connect() as connection:
        problems = _role_problems(connection, FORBIDDEN_ROLE_ATTRIBUTES)
    problems = [p for p in problems if p != "owns the database"]  # the owner runs DDL
    if problems:
        pytest.fail(
            f"TEST_MIGRATION_DATABASE_URL role {make_url(urls.migration).username!r} has "
            f"{', '.join(problems)}; it only needs to own the database.\n{ROLE_HINT}",
            pytrace=False,
        )


def test_application_role_cannot_create_tables() -> None:
    urls = _test_urls()
    table = f"mts_test_app_ddl_{uuid.uuid4().hex[:8]}"
    with _reachable_engine(urls.app) as engine, engine.connect() as connection:
        sqlstate: str | None = None
        try:
            connection.execute(text(f"CREATE TABLE public.{table} (id integer)"))
        except ProgrammingError as exc:
            sqlstate = _sqlstate(exc)
        finally:
            connection.rollback()  # never keep the table, even if CREATE succeeded
    if sqlstate != INSUFFICIENT_PRIVILEGE:
        outcome = "succeeded" if sqlstate is None else f"failed with SQLSTATE {sqlstate}"
        pytest.fail(
            f"CREATE TABLE as the application role {outcome}; expected insufficient privilege "
            f"({INSUFFICIENT_PRIVILEGE}).\n{ROLE_HINT}",
            pytrace=False,
        )


def test_application_role_has_dml_on_tables_created_by_migration_role() -> None:
    """Default privileges: tables (and their sequences) the owner creates are usable by the app."""
    urls = _test_urls()
    table = f"mts_test_app_dml_{uuid.uuid4().hex[:8]}"
    with _reachable_engine(urls.migration) as owner, _reachable_engine(urls.app) as app:
        with owner.begin() as connection:
            connection.execute(
                text(f"CREATE TABLE public.{table} (id serial PRIMARY KEY, value text NOT NULL)"),
            )
        try:
            denied: str | None = None
            try:
                with app.begin() as connection:
                    new_id = connection.execute(
                        text(f"INSERT INTO public.{table} (value) VALUES ('a') RETURNING id"),
                    ).scalar_one()
                    connection.execute(
                        text(f"UPDATE public.{table} SET value = 'b' WHERE id = :id"),
                        {"id": new_id},
                    )
                    value = connection.execute(
                        text(f"SELECT value FROM public.{table} WHERE id = :id"),
                        {"id": new_id},
                    ).scalar_one()
                    deleted = connection.execute(
                        text(f"DELETE FROM public.{table} WHERE id = :id"),
                        {"id": new_id},
                    ).rowcount
            except ProgrammingError as exc:
                denied = str(exc.orig).strip()
            if denied is not None:
                pytest.fail(
                    f"The application role cannot use a table created by the migration role "
                    f"(missing default privileges?).\n{ROLE_HINT}\nDriver error:\n{denied}",
                    pytrace=False,
                )
            assert (value, deleted) == ("b", 1)
        finally:
            with owner.begin() as connection:
                connection.execute(text(f"DROP TABLE IF EXISTS public.{table}"))
