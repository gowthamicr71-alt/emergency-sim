"""Database connection settings, engine and session factory.

Thread safety: the engine has a connection pool and is safe to share between
threads. A Session is NOT: every thread or request must open its own
short-lived session from the factory (the repository does this per call).
"""

from __future__ import annotations

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class DatabaseSettings(BaseSettings):
    """Database URLs, read from the environment or the git-ignored .env file.

    SecretStr hides the value (and its password) when printed or logged.
    """

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    database_url: SecretStr | None = None
    test_database_url: SecretStr | None = None


def make_engine(url: str) -> Engine:
    """Create an engine; ``pool_pre_ping`` replaces connections the server dropped."""
    return create_engine(url, pool_pre_ping=True)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Return a factory for short-lived sessions.

    ``expire_on_commit=False`` keeps loaded values readable after the commit,
    so the repository can return them once the session is closed.
    """
    return sessionmaker(engine, expire_on_commit=False)
