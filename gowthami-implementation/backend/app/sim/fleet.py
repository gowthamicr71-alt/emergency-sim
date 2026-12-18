# backend/app/sim/fleet.py   (owner: Gowthami)
"""Load stations and their vehicles from data/stations.csv.

The CSV belongs to Macario (illustrative data). Its columns must stay exactly:

    station_id,name,type,lat,lon,units

Each station is snapped to the nearest road node of the graph, and each of its `units`
becomes one Vehicle (Macario's classes from app/sim/entities.py), based at that node. The
vehicle category follows the station type through Station.unit_type.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from app.sim.entities import Station, Vehicle, make_vehicle

DEFAULT_STATIONS_CSV = Path(__file__).resolve().parents[3] / "data" / "stations.csv"
REQUIRED_COLUMNS = ("station_id", "name", "type", "lat", "lon", "units")


class FleetFormatError(ValueError):
    """The stations file is missing a column, or a row is malformed."""


@dataclass
class FleetLoad:
    """Everything read from the stations file, with the unit -> station link kept explicitly."""

    stations: list[Station]
    vehicles: list[Vehicle]
    station_of_unit: dict[int, int] = field(default_factory=dict)   # unit_id -> station_id

    def units_by_type(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for v in self.vehicles:
            counts[v.unit_type] = counts.get(v.unit_type, 0) + 1
        return counts


def read_station_rows(csv_path: Path | str = DEFAULT_STATIONS_CSV) -> list[dict]:
    """Parse and validate the CSV without touching the graph."""
    path = Path(csv_path)
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or tuple(reader.fieldnames) != REQUIRED_COLUMNS:
            raise FleetFormatError(
                f"{path.name}: columns must be exactly {','.join(REQUIRED_COLUMNS)}; "
                f"got {reader.fieldnames}")
        rows: list[dict] = []
        for line_no, row in enumerate(reader, start=2):
            try:
                rows.append({
                    "station_id": int(row["station_id"]),
                    "name": row["name"].strip(),
                    "type": row["type"].strip(),
                    "lat": float(row["lat"]),
                    "lon": float(row["lon"]),
                    "units": int(row["units"]),
                })
            except (TypeError, ValueError) as exc:
                raise FleetFormatError(f"{path.name} line {line_no}: {exc}") from exc
    if not rows:
        raise FleetFormatError(f"{path.name} has no stations")
    ids = [r["station_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise FleetFormatError(f"{path.name}: station_id values must be unique")
    names = [r["name"] for r in rows]
    if len(set(names)) != len(names):
        raise FleetFormatError(f"{path.name}: station names must be unique")
    for r in rows:
        if r["units"] < 0:
            raise FleetFormatError(f"station {r['station_id']}: units must be >= 0")
    return rows


def load_fleet_details(graph, csv_path: Path | str = DEFAULT_STATIONS_CSV) -> FleetLoad:
    """Stations and vehicles, plus which station each unit belongs to."""
    rows = read_station_rows(csv_path)
    stations: list[Station] = []
    vehicles: list[Vehicle] = []
    station_of_unit: dict[int, int] = {}
    for r in rows:
        node = graph.nearest_node(r["lat"], r["lon"])
        station = Station(r["station_id"], r["name"], r["type"], r["lat"], r["lon"], node)
        stations.append(station)
        for _ in range(r["units"]):
            unit_id = len(vehicles) + 1
            vehicles.append(make_vehicle(station.unit_type, unit_id, station.node_id))
            station_of_unit[unit_id] = station.station_id
    return FleetLoad(stations=stations, vehicles=vehicles, station_of_unit=station_of_unit)


def load_fleet(graph, csv_path: Path | str = DEFAULT_STATIONS_CSV):
    """The interface named in the guide: returns (list[Station], list[Vehicle])."""
    load = load_fleet_details(graph, csv_path)
    return load.stations, load.vehicles
