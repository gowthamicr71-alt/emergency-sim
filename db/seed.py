"""Fill a fresh database with stations, units and one admin user.

Command line:  python -m db.seed
Needs DATABASE_URL and ADMIN_PASSWORD in the environment (or .env), and the
cached map (data/cache/graph.graphml, created by sim/loader.py).

The station layout lives in sim/fleet.py, shared with the headless run.
Seeding twice changes nothing.
"""

from __future__ import annotations

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.users import Role
from db.repository import Repository
from db.session import PROJECT_ROOT, DatabaseSettings, make_engine, make_session_factory
from server.auth import WeakPasswordError, check_password_strength, hash_password
from sim.fleet import place_stations
from sim.road_graph import RoadGraph

ADMIN_USERNAME = "admin"


class SeedError(RuntimeError):
    """Seeding was refused; nothing was written."""


class SeedSettings(BaseSettings):
    """ADMIN_PASSWORD, read from the environment or the git-ignored .env file."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    admin_password: SecretStr | None = None


def seed_database(repo: Repository, graph: RoadGraph, admin_password: str | None) -> None:
    """Create the stations, units and admin user (if they do not exist yet).

    The password is checked before anything is written, so a weak password
    leaves the database untouched.
    """
    if not admin_password:
        raise SeedError("ADMIN_PASSWORD is not set")
    try:
        check_password_strength(admin_password, username=ADMIN_USERNAME)
    except WeakPasswordError as error:
        raise SeedError(f"ADMIN_PASSWORD is too weak: {error}") from error

    for station in place_stations(graph):
        spec = station.spec
        lat, lon = graph.position(station.node_id)
        station_id = repo.add_station(
            spec.name, spec.kind.value, node_id=station.node_id, lat=lat, lon=lon
        )
        for number in range(1, spec.count + 1):
            repo.add_unit(
                f"{spec.call_sign_prefix}-{number}",
                spec.unit_type,
                station_id,
                current_node=station.node_id,
            )

    if repo.find_user(ADMIN_USERNAME) is None:
        repo.create_user(ADMIN_USERNAME, hash_password(admin_password), Role.ADMIN)


def main(
    settings: DatabaseSettings | None = None, seed_settings: SeedSettings | None = None
) -> None:
    """Seed the database named by DATABASE_URL using the cached map."""
    from sim.loader import load_road_graph  # imported here: it pulls in osmnx

    secret = (settings or DatabaseSettings()).database_url
    if secret is None:
        raise SystemExit("DATABASE_URL is not set (see .env.example)")
    engine = make_engine(secret.get_secret_value())
    try:
        repo = Repository(make_session_factory(engine))
        password = (seed_settings or SeedSettings()).admin_password
        seed_database(repo, load_road_graph(), password.get_secret_value() if password else None)
    except SeedError as error:
        raise SystemExit(f"Seeding refused: {error}") from error
    finally:
        engine.dispose()
    print("Database seeded.")


if __name__ == "__main__":
    main()
