# backend/app/db/seed.py   (owner: Gowthami)
"""Seed stations and units from data/stations.csv. Safe to run any number of times.

    python -m app.db.seed            (from backend/, with DATABASE_URL and RYAN_REPO set)

The reference tables unit_type and incident_type are filled by schema.sql (Ryan's migration rows),
so this script only adds stations and units. Order: station -> unit.

Guarantees:
  * Nothing is deleted or truncated. Existing runs and dispatches are untouched.
  * Inserts use ON CONFLICT DO NOTHING (stations by name, units by call sign), so a repeat run adds nothing.
  * If a stored station or unit disagrees with the CSV, the seed raises SeedMismatch.
"""
from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.db.models import IncidentType, Station, Unit, UnitType
from app.db.session import session_scope
from app.sim.fleet import DEFAULT_STATIONS_CSV, FleetLoad, load_fleet_details

# CSV station type -> Ryan's StationKind
STATION_KIND = {"hospital": "HOSPITAL", "fire": "FIRE", "police": "POLICE"}
# CSV station type -> the unit type its units use (Ryan's UnitType codes)
UNIT_TYPE_OF_STATION = {"hospital": "AMBULANCE", "fire": "FIRE_ENGINE", "police": "POLICE_CAR"}
CALL_SIGN_PREFIX = {"hospital": "AMB", "fire": "FIRE", "police": "POL"}
# Ryan's reference rows are created by schema.sql; the seed refuses to run without them.
REQUIRED_REFERENCE = {"unit_type": 3, "incident_type": 4}


class SeedMismatch(RuntimeError):
    """The database holds a station or unit that differs from the CSV."""


class SeedError(RuntimeError):
    """The reference rows are missing: the schema was not applied."""


def _check_reference(session) -> None:
    for name, model in (("unit_type", UnitType), ("incident_type", IncidentType)):
        n = int(session.execute(select(func.count()).select_from(model)).scalar() or 0)
        if n < REQUIRED_REFERENCE[name]:
            raise SeedError(f"{name} has {n} rows; apply app/db/schema.sql first")


def _insert_stations(session, load: FleetLoad) -> int:
    rows = [{"name": s.name, "kind": STATION_KIND[s.type], "node_id": int(s.node_id),
             "lat": float(s.lat), "lon": float(s.lon)} for s in load.stations]
    result = session.execute(pg_insert(Station).values(rows).on_conflict_do_nothing())
    stored = {r.name: r for r in session.execute(select(Station)).scalars()}
    for s in load.stations:
        row = stored.get(s.name)
        if row is None:
            raise SeedMismatch(f"station {s.name!r} is missing after insert")
        if row.kind != STATION_KIND[s.type] or abs(row.lat - s.lat) > 1e-9 or abs(row.lon - s.lon) > 1e-9:
            raise SeedMismatch(f"station {s.name!r} differs from data/stations.csv")
    return int(result.rowcount or 0)


def _insert_units(session, load: FleetLoad) -> int:
    station_ids = {r.name: r.id for r in session.execute(select(Station)).scalars()}
    type_ids = {r.code: r.id for r in session.execute(select(UnitType)).scalars()}
    station_by_csv_id = {s.station_id: s for s in load.stations}
    rows = []
    for v in load.vehicles:
        station = station_by_csv_id[load.station_of_unit[v.unit_id]]
        code = UNIT_TYPE_OF_STATION[station.type]
        rows.append({"call_sign": f"{CALL_SIGN_PREFIX[station.type]}-{v.unit_id:02d}",
                     "unit_type_id": type_ids[code], "station_id": station_ids[station.name],
                     "status": "IDLE", "current_node": int(v.home_node)})
    result = session.execute(pg_insert(Unit).values(rows).on_conflict_do_nothing())
    stored = {r.call_sign: r for r in session.execute(select(Unit)).scalars()}
    for row in rows:
        have = stored.get(row["call_sign"])
        if have is None:
            raise SeedMismatch(f"unit {row['call_sign']} is missing after insert")
        if have.station_id != row["station_id"] or have.unit_type_id != row["unit_type_id"]:
            raise SeedMismatch(f"unit {row['call_sign']} differs from data/stations.csv")
    return int(result.rowcount or 0)


def seed_all(graph, csv_path: Path | str = DEFAULT_STATIONS_CSV) -> dict[str, int]:
    """Seed stations and units. Returns rows added per table (0 on a repeat run)."""
    load = load_fleet_details(graph, csv_path)
    with session_scope() as s:
        _check_reference(s)
        added = {"station": _insert_stations(s, load)}
        added["unit"] = _insert_units(s, load)
    return added


def counts() -> dict[str, int]:
    """Row count per table the seed fills, plus the two reference tables."""
    out = {}
    with session_scope() as s:
        for name, model in (("unit_type", UnitType), ("incident_type", IncidentType),
                            ("station", Station), ("unit", Unit)):
            out[name] = int(s.execute(select(func.count()).select_from(model)).scalar() or 0)
    return out


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point: snap stations to Ryan's city graph, seed, print what was added.

    Station junctions (station.node_id, unit.current_node) must be junctions of the graph the engine
    runs on, so the default is Ryan's Bengaluru graph (RYAN_REPO, map cache from MAP_CACHE).
    --grid uses the small development grid instead; its junction ids (about 0-200) are not city
    junctions, so never use it for the main database.
    """
    import argparse
    import os

    p = argparse.ArgumentParser(description="Seed stations and units.")
    p.add_argument("--grid", action="store_true", help="development grid instead of Ryan's city graph")
    args = p.parse_args(argv)
    if args.grid:
        from app.fake_engine import SyntheticRoadGraph
        graph = SyntheticRoadGraph()
    else:
        from app.integration import ryan_runner as R
        repo = os.environ.get("RYAN_REPO", "")
        if not repo:
            print("RYAN_REPO is not set (or pass --grid for the development grid)", file=sys.stderr)
            return 2
        cache = Path(R.DEFAULT_MAP_CACHE)
        if not (cache / "cache" / "graph.graphml").exists():
            print(f"no cached city graph in {cache}; set MAP_CACHE (the seed never downloads the map)",
                  file=sys.stderr)
            return 2
        graph = R.load_graph(R.import_ryan(repo), cache)
    added = seed_all(graph)
    print("rows added:", added)
    print("table counts:", counts())
    return 0


if __name__ == "__main__":
    sys.exit(main())
