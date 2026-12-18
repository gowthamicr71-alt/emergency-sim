# backend/app/integration/ryan_runner.py   (owner: Gowthami)
"""Run Ryan's real SimulationEngine headless and log trips for the ETA model.

Nothing here reimplements Ryan's engine. It imports his modules from RYAN_REPO (read only) and
uses his map loader, fleet builder, incident generator, traffic model, router and dispatch
engine. The only things this file decides are:

* which stations and units exist (from Macario's data/stations.csv, validated by app/sim/fleet.py),
* the incident mix and on-scene times from the brief (set through Ryan's GeneratorConfig),
* what gets logged: one row per dispatch, with the features known at dispatch time.

Ryan's SmartStrategy calls an ETA hook for every candidate unit. FeatureLogger records the
feature row for each candidate and returns Ryan's own estimate, so the dispatch decisions are
exactly Ryan's A* behaviour. The model is evaluated against that estimate as the baseline.
"""
from __future__ import annotations

import csv
import importlib
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.integration.ryan_adapter import (
    UNIT_TYPE_CODES,
    AdapterError,
    RyanEtaPredictor,
)
from app.sim.fleet import read_station_rows

DATA_SOURCE = "ryan-engine"
BACKEND = Path(__file__).resolve().parents[2]
DEFAULT_STATIONS_CSV = BACKEND.parent.parent / "macario-implementation" / "data" / "stations.csv"
# The city-wide Bengaluru road network, the same graph and cache the live engine uses
# (Macario's app/adapters/ryan_engine.py), so persisted results describe the network the dashboard shows.
# Default: CAPSTONE-PROJECT/maps-cache/city, the same folder Macario's adapter uses. Set MAP_CACHE to move it.
DEFAULT_MAP_CACHE = Path(os.environ.get("MAP_CACHE", str(BACKEND.parent.parent / "maps-cache" / "city")))
MAP_BOX = {"north": 13.14, "south": 12.83, "east": 77.78, "west": 77.46}
# Legacy: the stations-area box used before the city-wide network. Its outputs are archived, not used.
LEGACY_STATIONS_MAP_CACHE = BACKEND.parent / "maps-cache"
LEGACY_STATIONS_MAP_BOX = {"north": 12.96, "south": 12.90, "east": 77.62, "west": 77.56}

# Incident mix and mean on-scene minutes from the brief, in Ryan's IncidentType names.
TYPE_PROBABILITIES = {"MEDICAL": 0.30, "TRAFFIC_ACCIDENT": 0.35, "FIRE": 0.15, "CRIME": 0.20}
SERVICE_MINUTES = {"MEDICAL": 20.0, "TRAFFIC_ACCIDENT": 25.0, "FIRE": 40.0, "CRIME": 15.0}
PEAK_MULTIPLIER = 2.0
DEFAULT_TICK_S = 5.0

STATION_KIND = {"hospital": "HOSPITAL", "fire": "FIRE", "police": "POLICE"}
STATION_UNIT = {"hospital": "AMBULANCE", "fire": "FIRE_ENGINE", "police": "POLICE_CAR"}

TRIP_FIELDS = (
    "data_source", "strategy", "rate_per_hour", "seed", "incident_id", "incident_type", "severity",
    "unit_id", "unit_type", "incident_node", "reported_at", "assigned_at", "arrived_at",
    "planned_drive_s", "actual_eta_s", "astar_eta_s", "baseline_eta_s", "route_km", "n_junctions",
    "hour", "is_weekend", "mean_congestion", "n_signals",
)


class RyanRepoError(RuntimeError):
    """RYAN_REPO does not point at a folder with Ryan's sim/ and core/."""


def import_ryan(ryan_repo: str | Path) -> dict[str, Any]:
    """Import Ryan's modules from ``ryan_repo`` and return them by short name."""
    repo = Path(ryan_repo)
    if not (repo / "sim" / "engine.py").exists() or not (repo / "core" / "strategies.py").exists():
        raise RyanRepoError(f"RYAN_REPO={repo} does not contain Ryan's sim/ and core/")
    if str(repo) not in sys.path:
        sys.path.insert(0, str(repo))
    names = {
        "engine": "sim.engine", "fleet": "sim.fleet", "generator": "sim.generator",
        "loader": "sim.loader", "routing": "sim.routing", "traffic": "sim.traffic",
        "manager": "core.manager", "strategies": "core.strategies", "scheduling": "core.scheduling",
        "incident": "core.incident", "vehicles": "core.vehicles",
    }
    return {short: importlib.import_module(full) for short, full in names.items()}


@dataclass
class FeatureLogger(RyanEtaPredictor):
    """Ryan's ETA hook that records features per candidate and returns Ryan's own estimate."""

    candidates: dict[tuple[int, int], dict[str, Any]] = field(default_factory=dict, init=False)

    def __call__(self, unit: Any, incident: Any, route: Any) -> float:
        baseline = float(route.total_time_s) * float(unit.speed_factor())
        try:
            row = self.features(unit, incident, route)
        except (AdapterError, KeyError, TypeError, ValueError, AttributeError):
            self.fallbacks += 1
            return baseline
        self.candidates[(int(incident.id), int(unit.unit_id))] = row
        return baseline


@dataclass
class RealTripRecorder:
    """Ryan's DispatchRecorder: one row per dispatch, completed when the unit arrives."""

    logger: FeatureLogger
    unit_types: dict[int, str]
    context: dict[str, Any]
    rows: dict[int, dict[str, Any]] = field(default_factory=dict)
    returned: int = 0
    # engine incident id -> junction, filled by IncidentTap. Used when Ryan's DispatchRecord has no
    # incident_node field (the canonical engine, commit 980e6d6).
    incident_nodes: dict[int, int] = field(default_factory=dict)

    def dispatched(self, record: Any) -> None:
        incident_id = int(record.incident_id)
        features = self.logger.candidates.pop((incident_id, int(record.unit_id)), {})
        # Other units evaluated for this incident are no longer needed.
        for key in [k for k in self.logger.candidates if k[0] == incident_id]:
            del self.logger.candidates[key]
        row = {
            **self.context,
            "incident_id": record.incident_id,
            "incident_type": record.incident_type.value,
            "severity": record.severity,
            "unit_id": record.unit_id,
            "unit_type": self.unit_types[record.unit_id],
            "incident_node": incident_node_of(record, self.incident_nodes),
            "reported_at": record.reported_at,
            "assigned_at": record.assigned_at,
            "arrived_at": None,
            "planned_drive_s": record.planned_drive_s,
            "baseline_eta_s": record.planned_drive_s,
            "astar_eta_s": features.get("astar_eta_s"),
            "route_km": features.get("route_km"),
            "n_junctions": features.get("n_junctions"),
            "hour": features.get("hour"),
            "is_weekend": features.get("is_weekend"),
            "mean_congestion": features.get("mean_congestion"),
            "n_signals": features.get("n_signals"),
        }
        self.rows[record.incident_id] = row

    def arrived(self, record: Any) -> None:
        row = self.rows.get(record.incident_id)
        if row is not None:
            row["arrived_at"] = record.arrived_at
            row["actual_eta_s"] = record.arrived_at - record.assigned_at

    def completed(self, record: Any) -> None:
        return None

    def returned_home(self, unit_id: int, node_id: int) -> None:
        self.returned += 1

    def finished_rows(self) -> list[dict[str, Any]]:
        return [r for r in self.rows.values() if r["arrived_at"] is not None]


def load_graph(ryan: dict[str, Any], cache_dir: Path = DEFAULT_MAP_CACHE):
    """Ryan's road network for the stations' area (downloaded once, then cached)."""
    box = ryan["loader"].BoundingBox(**MAP_BOX)
    cache_dir.mkdir(parents=True, exist_ok=True)
    return ryan["loader"].load_road_graph(box, data_dir=cache_dir)


def placed_stations(ryan: dict[str, Any], graph: Any, csv_path: Path = DEFAULT_STATIONS_CSV):
    """Macario's stations, snapped to Ryan's junctions, as Ryan's PlacedStation objects."""
    fleet, vehicles = ryan["fleet"], ryan["vehicles"]
    incident = ryan["incident"]
    placed = []
    for row in read_station_rows(csv_path):
        kind_name = row["type"]
        if kind_name not in STATION_KIND:
            raise ValueError(f"station {row['station_id']}: unknown type {kind_name!r}")
        spec = fleet.StationSpec(
            name=row["name"],
            kind=getattr(incident.StationKind, STATION_KIND[kind_name]),
            position=(0.0, 0.0),  # unused: the station is placed from its own coordinates
            unit_type=getattr(vehicles.UnitType, STATION_UNIT[kind_name]),
            count=row["units"],
            call_sign_prefix=f"S{row['station_id']}",
        )
        node = graph.nearest_node(row["lat"], row["lon"])
        placed.append(fleet.PlacedStation(spec, node))
    return placed


class HorizonSource:
    """Wraps Ryan's incident generator so that no incident is reported after ``cutoff_s``.

    Ryan's engine asks its source for new incidents on every tick. Without this wrapper, a run's
    drain phase (finishing dispatches after the horizon) keeps receiving new incidents, so the
    stored run would contain incidents outside the experiment. The wrapper hands out the incidents
    up to the cutoff once and nothing afterwards. Ryan's generator is not modified.
    """

    def __init__(self, inner: Any, cutoff_s: float) -> None:
        self._inner = inner
        self._cutoff_s = float(cutoff_s)
        self._closed = False

    def generate_until(self, until_s: float) -> list:
        if self._closed:
            return []
        if until_s >= self._cutoff_s:
            self._closed = True
            return self._inner.generate_until(self._cutoff_s)
        return self._inner.generate_until(until_s)

    def service_time_s(self, incident: Any) -> float:
        return self._inner.service_time_s(incident)


def incident_node_of(record: Any, nodes: dict[int, int]) -> int | None:
    """The incident's junction: Ryan's record field if his engine has it, else the tapped value."""
    node = getattr(record, "incident_node", None)
    if node is not None:
        return node
    return nodes.get(int(record.incident_id))


class IncidentTap:
    """Passes Ryan's incident source through unchanged and remembers each incident's junction."""

    def __init__(self, inner: Any, nodes: dict[int, int]) -> None:
        self._inner = inner
        self.nodes = nodes

    def generate_until(self, until_s: float) -> list:
        incidents = self._inner.generate_until(until_s)
        for incident in incidents:
            self.nodes[int(incident.id)] = int(incident.node_id)
        return incidents

    def service_time_s(self, incident: Any) -> float:
        return self._inner.service_time_s(incident)


def engine_reports_returns(engine_module: Any) -> bool:
    """True if Ryan's engine calls recorder.returned_home itself (his archive version does)."""
    protocol = getattr(engine_module, "DispatchRecorder", None)
    return protocol is not None and hasattr(protocol, "returned_home")


def watch_returns(engine: Any) -> None:
    """Report units arriving home to the engine's current recorder, read from Ryan's snapshots.

    Ryan's canonical engine (commit 980e6d6) drives units home and sets them IDLE, but does not
    tell the recorder. This wraps tick() on this engine instance only: after each tick, a unit
    whose status went from RETURNING to IDLE has arrived home, and recorder.returned_home is
    called for it. Time resolution is one tick. Ryan's code is not modified. Calling it twice on
    the same engine has no further effect.
    """
    if getattr(engine, "_returns_watched", False):
        return
    original_tick = engine.tick
    last = {u.unit_id: u.status.value for u in engine.snapshot().units}

    def tick_and_watch(dt_s: float):
        snap = original_tick(dt_s)
        for unit in snap.units:
            before = last.get(unit.unit_id)
            now = unit.status.value
            last[unit.unit_id] = now
            if before == "RETURNING" and now == "IDLE":
                recorder = getattr(engine, "_recorder", None)
                hook = getattr(recorder, "returned_home", None)
                if hook is not None:
                    hook(unit.unit_id, unit.node_id)
        return snap

    engine.tick = tick_and_watch
    engine._returns_watched = True


def ryan_traffic_rng(traffic_module: Any, seed: int):
    """The seeded random stream for Ryan's TrafficModel, for either engine version.

    Ryan's archive version defines ``sim.traffic.traffic_rng``; the canonical engine
    (ryan-engine-head, commit 980e6d6) moved it to ``scripts/run_headless.py``. Both use the same
    formula (child 2 of the seed), so falling back to it gives the identical stream.
    """
    fn = getattr(traffic_module, "traffic_rng", None)
    if fn is not None:
        return fn(seed)
    import numpy as np
    return np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(2,)))


def build_engine(ryan: dict[str, Any], graph: Any, *, seed: int, strategy: str,
                 rate_per_hour: float, csv_path: Path = DEFAULT_STATIONS_CSV,
                 recorder_context: dict[str, Any] | None = None,
                 horizon_s: float | None = None):
    """A Ryan SimulationEngine with the stations.csv fleet and the brief's incident mix.

    If ``horizon_s`` is given, no incident is reported after that simulation time (see HorizonSource).
    Returns (engine, recorder, logger).
    """
    if strategy not in ("naive", "smart"):
        raise ValueError("strategy must be 'naive' or 'smart'")
    traffic = ryan["traffic"].TrafficModel(graph, ryan_traffic_rng(ryan["traffic"], seed))

    def router(src: int, dst: int, current_traffic: Any):
        return ryan["routing"].astar(graph, src, dst, current_traffic)

    logger = FeatureLogger(graph, traffic)
    if strategy == "smart":
        chosen = ryan["strategies"].SmartStrategy(eta_predictor=logger)
    else:
        chosen = ryan["strategies"].NaiveStrategy(graph.position)
    policy = ryan["scheduling"].PriorityAgeingPolicy(lambda: traffic.now_s, 1.0 / 600.0)
    manager = ryan["manager"].DispatchManager(policy, chosen, router, traffic)

    units, station_nodes = ryan["fleet"].build_fleet(placed_stations(ryan, graph, csv_path))
    for unit in units:
        manager.add_unit(unit)
    unit_types = {u.unit_id: UNIT_TYPE_CODES[u.unit_type.value] for u in units}

    incident = ryan["incident"]
    types = {incident.IncidentType[k]: v for k, v in TYPE_PROBABILITIES.items()}
    service = {incident.IncidentType[k]: v for k, v in SERVICE_MINUTES.items()}
    gen_module = ryan["generator"]
    config = gen_module.GeneratorConfig(
        base_rate_per_hour=float(rate_per_hour),
        peak_rate_per_hour=float(rate_per_hour) * PEAK_MULTIPLIER,
        type_probabilities=types,
        mean_service_minutes=service,
    )
    generator = gen_module.IncidentGenerator(graph, seed, config=config)
    context = {"data_source": DATA_SOURCE, "strategy": strategy,
               "rate_per_hour": float(rate_per_hour), "seed": int(seed),
               **(recorder_context or {})}
    recorder = RealTripRecorder(logger, unit_types, context)
    source = generator if horizon_s is None else HorizonSource(generator, horizon_s)
    source = IncidentTap(source, recorder.incident_nodes)
    engine = ryan["engine"].SimulationEngine(graph, manager, traffic, source, router,
                                             station_nodes, recorder=recorder)
    if not engine_reports_returns(ryan["engine"]):
        watch_returns(engine)
    return engine, recorder, logger


def run_horizon(engine: Any, horizon_s: float, tick_s: float = DEFAULT_TICK_S,
                drain_cap_s: float = 6 * 3600.0) -> dict[str, Any]:
    """Tick for horizon_s, then keep ticking until every dispatched unit has arrived."""
    steps = round(horizon_s / tick_s)
    for _ in range(steps):
        engine.tick(tick_s)
    waited = 0.0
    while waited < drain_cap_s:
        snap = engine.snapshot()
        if snap.queue_length == 0 and snap.arrived == snap.dispatched:
            break
        engine.tick(tick_s)
        waited += tick_s
    snap = engine.snapshot()
    return {"reported": snap.reported, "dispatched": snap.dispatched, "arrived": snap.arrived,
            "queue_left": snap.queue_length, "reroutes": snap.reroutes, "sim_end_s": snap.now_s,
            "drained": snap.queue_length == 0 and snap.arrived == snap.dispatched}


def write_trips(path: Path, rows: list[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=TRIP_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)
