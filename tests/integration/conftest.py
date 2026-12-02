"""Shared fixtures for tests that need a real PostgreSQL database.

The URL comes from TEST_DATABASE_URL (environment or .env). These tests DELETE
everything in that database, so the database name must end in "_test".
To skip them on purpose, run:  pytest -m "not postgres"
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from db.migrate import upgrade_to_head
from db.models import Base
from db.repository import Repository
from db.session import DatabaseSettings, make_engine, make_session_factory


@pytest.fixture(scope="session")
def database_url() -> str:
    """Return the test database URL, refusing anything that is not a test database."""
    secret = DatabaseSettings().test_database_url
    if secret is None:
        pytest.fail(
            "TEST_DATABASE_URL is not set. Set it (see .env.example), "
            'or deselect these tests with: pytest -m "not postgres"'
        )
    url = secret.get_secret_value()
    name = make_url(url).database or ""
    if not name.endswith("_test"):
        pytest.fail(f"refusing to wipe database {name!r}: its name must end in _test")
    return url


@pytest.fixture(scope="session")
def engine(database_url: str) -> Iterator[Engine]:
    """An engine on a freshly migrated, empty schema."""
    result = make_engine(database_url)
    reset_schema(result)
    upgrade_to_head(database_url)
    yield result
    result.dispose()


def reset_schema(engine: Engine) -> None:
    """Drop every table, view and function by recreating the public schema."""
    with engine.begin() as connection:
        # If another connection still holds a lock, fail after 10 s with a clear
        # error instead of waiting forever.
        connection.execute(text("SET LOCAL lock_timeout = '10s'"))
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))


@pytest.fixture
def sessions(engine: Engine) -> Iterator[sessionmaker[Session]]:
    """A session factory on empty tables (reference data is kept)."""
    tables = ", ".join(
        table.name
        for table in Base.metadata.sorted_tables
        if table.name not in ("unit_type", "incident_type")
    )
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL lock_timeout = '10s'"))
        # Table names come from our own model definitions, never from user input.
        connection.execute(text("TRUNCATE " + tables + " RESTART IDENTITY CASCADE"))
    yield make_session_factory(engine)


@pytest.fixture
def repo(sessions: sessionmaker[Session]) -> Repository:
    """A repository on empty tables."""
    return Repository(sessions)
