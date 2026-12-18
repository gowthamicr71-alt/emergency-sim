# backend/app/db/session.py   (owner: Gowthami)
"""Database connection and transaction handling.

The URL comes only from environment variables (never from source code):

    DATABASE_URL       postgresql+psycopg2://USER:PASSWORD@HOST:PORT/emergency_sim
    TEST_DATABASE_URL  same form, database name must end in "_test" (see test_url())

Use `session_scope()` for every unit of work: it commits when the block succeeds and rolls
back when anything raises, so a failed operation never leaves half-written rows behind.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

PRODUCTION_DB_NAME = "emergency_sim"

_engine: Engine | None = None
_factory: sessionmaker | None = None


class DatabaseConfigError(RuntimeError):
    """The database URL is missing or unsafe to use for the requested purpose."""


def database_url(env_var: str = "DATABASE_URL") -> str:
    """Read the connection URL from the environment; refuse to guess a password."""
    url = os.getenv(env_var, "").strip()
    if not url:
        raise DatabaseConfigError(
            f"{env_var} is not set. Put it in your environment (see .env.example); "
            "the project never stores credentials in code.")
    if not url.startswith("postgresql"):
        raise DatabaseConfigError(f"{env_var} must be a PostgreSQL URL")
    return url


def destructive_test_url() -> str:
    """The URL for destructive tests. Must name a database ending in '_test'.

    This stops a test run from ever pointing at the real emergency_sim database.
    """
    url = database_url("TEST_DATABASE_URL")
    name = url.rsplit("/", 1)[-1].split("?", 1)[0]
    if not name.endswith("_test") or name == PRODUCTION_DB_NAME:
        raise DatabaseConfigError(
            f"TEST_DATABASE_URL must point at a database whose name ends in '_test' "
            f"(got {name!r}). Refusing to run destructive tests here.")
    return url


def make_engine(url: str) -> Engine:
    """Engine with connection health checks: a dead pooled connection is replaced, not reused."""
    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5, future=True)


def configure(url: str) -> Engine:
    """Point this process at a database. Tests call this with the test URL."""
    global _engine, _factory
    if _engine is not None:
        _engine.dispose()
    _engine = make_engine(url)
    _factory = sessionmaker(bind=_engine, expire_on_commit=False, autoflush=False)
    return _engine


def get_engine() -> Engine:
    """The engine for DATABASE_URL, created on first use."""
    if _engine is None:
        configure(database_url())
    assert _engine is not None
    return _engine


def dispose() -> None:
    """Close every pooled connection (used between test sessions)."""
    global _engine, _factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _factory = None


def health_check() -> bool:
    """True if the database answers a trivial query."""
    with get_engine().connect() as conn:
        return conn.execute(text("SELECT 1")).scalar() == 1


@contextmanager
def session_scope() -> Iterator[Session]:
    """Commit on success, roll back on any exception, always close the session."""
    if _factory is None:
        get_engine()
    assert _factory is not None
    session: Session = _factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
