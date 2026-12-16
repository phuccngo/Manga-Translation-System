"""SQLAlchemy engine factory (minimal infrastructure for the scaffold)."""

from sqlalchemy import Engine, Pool, create_engine


def create_db_engine(
    database_url: str,
    *,
    echo: bool = False,
    poolclass: type[Pool] | None = None,
) -> Engine:
    """Create an engine for ``database_url``.

    ``pool_pre_ping`` makes stale connections fail fast instead of on first use.
    Pass ``poolclass=NullPool`` for one-shot tools such as migrations.
    """
    if poolclass is None:
        return create_engine(database_url, pool_pre_ping=True, echo=echo)
    return create_engine(database_url, pool_pre_ping=True, echo=echo, poolclass=poolclass)
