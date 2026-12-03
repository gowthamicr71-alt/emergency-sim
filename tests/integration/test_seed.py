"""Tests for db/seed.py."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest

import sim.loader
from core.users import Role
from core.vehicles import UnitType
from db import migrate, seed
from db.repository import Repository
from db.seed import SeedError, seed_database
from db.session import DatabaseSettings
from server.auth import verify_password
from tests.fixtures.graphs import random_city

pytestmark = pytest.mark.postgres

GOOD_PASSWORD = "Kengeri-Dispatch-2026!"  # pragma: allowlist secret (test only)


def test_seed_creates_stations_units_and_a_hashed_admin(repo: Repository) -> None:
    graph = random_city().to_road_graph()
    seed_database(repo, graph, admin_password=GOOD_PASSWORD)
    units = repo.list_units()
    assert Counter(u.unit_type for u in units) == {
        UnitType.AMBULANCE: 6,
        UnitType.FIRE_ENGINE: 2,
        UnitType.POLICE_CAR: 4,
    }
    assert all(graph.has_node(u.current_node) for u in units)
    admin = repo.find_user("admin")
    assert admin is not None
    assert admin.role is Role.ADMIN
    assert GOOD_PASSWORD not in admin.password_hash
    assert verify_password(GOOD_PASSWORD, admin.password_hash)


def test_seeding_twice_changes_nothing(repo: Repository) -> None:
    graph = random_city().to_road_graph()
    seed_database(repo, graph, admin_password=GOOD_PASSWORD)
    first_units = repo.list_units()
    first_admin = repo.find_user("admin")
    seed_database(repo, graph, admin_password="Another-Password-99")  # pragma: allowlist secret
    assert repo.list_units() == first_units
    assert repo.find_user("admin") == first_admin


@pytest.mark.parametrize("password", [None, "", "CHANGE_ME", "short", "Admin-Password-123"])
def test_missing_or_weak_admin_password_is_refused(repo: Repository, password: str | None) -> None:
    with pytest.raises(SeedError, match="ADMIN_PASSWORD"):
        seed_database(repo, random_city().to_road_graph(), admin_password=password)
    assert repo.list_units() == []
    assert repo.find_user("admin") is None


# ------------------------------------------------------------ command line


def settings_for(url: str | None) -> DatabaseSettings:
    """Settings that ignore the real .env file."""
    return DatabaseSettings(_env_file=None, database_url=url)  # type: ignore[call-arg]


def test_command_line_seed_uses_database_url_and_admin_password(
    repo: Repository, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sim.loader, "load_road_graph", lambda: random_city().to_road_graph())
    monkeypatch.setenv("ADMIN_PASSWORD", GOOD_PASSWORD)
    seed.main(settings_for(database_url))
    assert len(repo.list_units()) == 12


def test_command_line_seed_refuses_a_weak_password(
    repo: Repository, database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sim.loader, "load_road_graph", lambda: random_city().to_road_graph())
    monkeypatch.setenv("ADMIN_PASSWORD", "weak")
    with pytest.raises(SystemExit, match="ADMIN_PASSWORD"):
        seed.main(settings_for(database_url))
    assert repo.list_units() == []


@pytest.mark.parametrize("command", [seed.main, migrate.main])
def test_command_line_tools_need_database_url(
    command: Callable[[DatabaseSettings], None], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SystemExit, match="DATABASE_URL"):
        command(settings_for(None))


def test_command_line_migrate_is_safe_to_repeat(database_url: str, repo: Repository) -> None:
    migrate.main(settings_for(database_url))  # already up to date: changes nothing
    assert repo.list_units() == []


def test_stations_are_spread_over_the_map(repo: Repository) -> None:
    """Five stations at five different junctions (units start at their station)."""
    seed_database(repo, random_city().to_road_graph(), admin_password=GOOD_PASSWORD)
    nodes_by_station: dict[int, set[int]] = {}
    for unit in repo.list_units():
        nodes_by_station.setdefault(unit.station_id, set()).add(unit.current_node)
    assert len(nodes_by_station) == 5
    assert all(len(nodes) == 1 for nodes in nodes_by_station.values())
    assert len({node for nodes in nodes_by_station.values() for node in nodes}) == 5


def test_command_line_seed_reads_the_admin_password_from_the_env_file(
    repo: Repository, database_url: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The README says to put ADMIN_PASSWORD in .env, so the seed must read it there."""
    env_file = tmp_path / ".env"
    env_file.write_text(f"ADMIN_PASSWORD={GOOD_PASSWORD}\n", encoding="utf-8")
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    monkeypatch.setattr(sim.loader, "load_road_graph", lambda: random_city().to_road_graph())
    seed.main(settings_for(database_url), seed.SeedSettings(_env_file=env_file))  # type: ignore[call-arg]
    assert len(repo.list_units()) == 12
