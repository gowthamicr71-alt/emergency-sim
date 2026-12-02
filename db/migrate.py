"""Run the Alembic migrations from Python (used by tests, the seed script and setup).

Command line:  python -m db.migrate     (upgrades DATABASE_URL to the newest version)
"""

from __future__ import annotations

from alembic import command
from alembic.config import Config

from db.session import PROJECT_ROOT, DatabaseSettings


def _config(url: str) -> Config:
    """Return an Alembic config that will connect to ``url``."""
    config = Config(str(PROJECT_ROOT / "alembic.ini"))
    config.attributes["database_url"] = url  # kept in memory, never written to a file
    return config


def upgrade_to_head(url: str) -> None:
    """Apply every migration that has not been applied yet."""
    command.upgrade(_config(url), "head")


def downgrade_to_base(url: str) -> None:
    """Undo every migration (removes all tables; for tests)."""
    command.downgrade(_config(url), "base")


def main(settings: DatabaseSettings | None = None) -> None:
    """Upgrade the database named by DATABASE_URL."""
    secret = (settings or DatabaseSettings()).database_url
    if secret is None:
        raise SystemExit("DATABASE_URL is not set (see .env.example)")
    upgrade_to_head(secret.get_secret_value())
    print("Database is up to date.")


if __name__ == "__main__":
    main()
