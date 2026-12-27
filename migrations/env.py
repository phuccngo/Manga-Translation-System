"""Alembic environment.

The database URL is resolved in this order (never hardcoded in alembic.ini):

1. ``config.attributes["db_url"]`` — set by code that runs Alembic programmatically
   (e.g. integration tests targeting ``TEST_MIGRATION_DATABASE_URL``);
2. ``alembic -x db_url=...`` on the command line;
3. ``MIGRATION_DATABASE_URL`` from the environment / ``.env`` via ``Settings``.

Migrations run as the database owner role. There is deliberately no fallback to
``DATABASE_URL``: the application role has no DDL privileges (Issue #6).
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import MetaData, pool

from manga_translation.config import Settings
from manga_translation.db import create_db_engine

config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

# No ORM models yet; business tables are added by later Issues.
target_metadata: MetaData | None = None


def _database_url() -> str:
    from_code = config.attributes.get("db_url")
    if from_code:
        return str(from_code)
    from_cli = context.get_x_argument(as_dictionary=True).get("db_url")
    if from_cli:
        return from_cli
    from_settings = Settings().migration_database_url  # filled from env / .env
    if from_settings is not None:
        return str(from_settings)
    raise RuntimeError(
        "No migration database URL: set MIGRATION_DATABASE_URL in .env (the database owner "
        "role, see .env.example) or pass `alembic -x db_url=...`. DATABASE_URL is not used: "
        "the application role cannot run DDL."
    )


def run_migrations_offline() -> None:
    """Emit SQL to stdout without connecting to a database."""
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live database connection."""
    engine = create_db_engine(_database_url(), poolclass=pool.NullPool)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=target_metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
