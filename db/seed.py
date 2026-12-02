"""Fill a fresh database with stations, units and one admin user.

Command line:  python -m db.seed
Needs DATABASE_URL and ADMIN_PASSWORD in the environment (or .env), and the
cached map (data/cache/graph.graphml, created by sim/loader.py).

Stations are placed at fixed fractions of the map area and snapped to the
nearest road junction, so the layout works for any map area. Their names are
generic on purpose: they are simulated, not real buildings.
Seeding twice changes nothing.
"""

from __future__ import annotations

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.users import Role
from core.vehicles import UnitType
from db.repository import Repository
from db.session import PROJECT_ROOT, DatabaseSettings, make_engine, make_session_factory
from server.auth import WeakPasswordError, check_password_strength, hash_password
from sim.road_graph import RoadGraph

ADMIN_USERNAME = "admin"

# (name, kind, position as fractions of the map (south->north, west->east),
#  unit type, number of units, call sign prefix)
STATION_LAYOUT = [
    ("Simulated Hospital A", "HOSPITAL", (0.3, 0.3), UnitType.AMBULANCE, 3, "AMB-A"),
    ("Simulated Hospital B", "HOSPITAL", (0.7, 0.7), UnitType.AMBULANCE, 3, "AMB-B"),
    ("Simulated Fire Station", "FIRE", (0.5, 0.5), UnitType.FIRE_ENGINE, 2, "FIRE"),
    ("Simulated Police North", "POLICE", (0.8, 0.2), UnitType.POLICE_CAR, 2, "POL-N"),
    ("Simulated Police South", "POLICE", (0.2, 0.8), UnitType.POLICE_CAR, 2, "POL-S"),
]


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

    positions = [graph.position(node) for node in graph.node_ids()]
    south, north = min(p[0] for p in positions), max(p[0] for p in positions)
    west, east = min(p[1] for p in positions), max(p[1] for p in positions)

    for name, kind, (up, right), unit_type, count, prefix in STATION_LAYOUT:
        node = graph.nearest_node(south + up * (north - south), west + right * (east - west))
        lat, lon = graph.position(node)
        station_id = repo.add_station(name, kind, node_id=node, lat=lat, lon=lon)
        for number in range(1, count + 1):
            repo.add_unit(f"{prefix}-{number}", unit_type, station_id, current_node=node)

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
