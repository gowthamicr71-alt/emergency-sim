"""Alembic environment: connects to the database and runs the migrations.

The URL comes from ``db/migrate.py`` (``config.attributes["database_url"]``)
or, when the ``alembic`` command is used directly, from DATABASE_URL.
"""

from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine, pool

from db.models import Base
from db.session import DatabaseSettings

config = context.config


def database_url() -> str:
    """Return the URL to migrate; refuse to guess if none is configured."""
    given = config.attributes.get("database_url")
    if isinstance(given, str):
        return given
    secret = DatabaseSettings().database_url
    if secret is None:
        raise RuntimeError("DATABASE_URL is not set (see .env.example)")
    return secret.get_secret_value()


def run_migrations() -> None:
    """Run every pending migration inside one transaction."""
    engine = create_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations()
