# backend/app/adapters/ryan_engine.py   (owner: Macario)
"""Ryan's SimulationEngine behind the server's engine contract (see contracts.py).

ENGINE=ryan and RYAN_REPO=<folder that contains Ryan's core/ and sim/>.

Ryan's code is loaded at run time from RYAN_REPO, so this file imports nothing of his
at the top. By default (MAP_SOURCE=osm) the map is Ryan's OpenStreetMap road graph for the full Bengaluru
city box (CITY_BOX, about 199,000 junctions), loaded once per process with his loader and cached
in MAP_CACHE. Stations and units come from data/stations.csv
(9 stations, 18 units; Ryan's default 12-unit layout is not used). Incidents come from
Ryan's generator. MAP_SOURCE=grid keeps the old synthetic grid for offline tests only.

What the dashboard gets that Ryan's engine does not provide:
  * routes: the adapter asks Ryan's A* (sim.routing.astar, with the live traffic) for the
    path of each unit en route to an incident; it is not read from the engine's vehicles;
  * congested roads: every road whose congestion factor from Ryan's TrafficModel is above 1;
  * traffic signals are an empty list (Ryan's engine has no signals, and Macario's signal
    model is not wired in), and the green corridor is empty;
  * the list of waiting incidents: Ryan exposes only the queue length, so the adapter
    keeps the incidents it reported itself and lists the ones with no dispatch yet as
    "waiting".
Incident types from the dashboard are mapped to Ryan's four types (see INCIDENT_MAP).
"""
from __future__ import annotations

import itertools
import math
import sys
import threading
from collections import namedtuple
from pathlib import Path
from statistics import mean
from typing import Any

from app.adapters import alt, graph_index
from app.fake_engine import SyntheticRoadGraph, haversine_m

# Ryan's traffic model keys a jam by (u, v, key); this is the shape its congestion_factor reads.
_EdgeKey = namedtuple("_EdgeKey", "u v key")

# Dashboard incident name -> Ryan's IncidentType value.
INCIDENT_MAP: dict[str, str] = {
    "cardiac": "MEDICAL", "fall": "MEDICAL", "accident": "TRAFFIC_ACCIDENT",
    "fire": "FIRE", "gas_leak": "FIRE", "theft": "CRIME", "assault": "CRIME",
}
# Ryan's IncidentType value -> the name the dashboard shows.
INCIDENT_NAME: dict[str, str] = {
    "MEDICAL": "cardiac", "TRAFFIC_ACCIDENT": "accident", "FIRE": "fire", "CRIME": "theft",
}
UNIT_TYPE_NAME = {"AMBULANCE": "ambulance", "FIRE_ENGINE": "fire_engine", "POLICE_CAR": "patrol_car"}
UNIT_STATUS_NAME = {"IDLE": "idle", "EN_ROUTE": "en_route", "ON_SCENE": "on_scene",
                    "RETURNING": "returning"}
STATION_KIND_NAME = {"HOSPITAL": "hospital", "FIRE": "fire", "POLICE": "police"}
DEFAULT_SEVERITY = 3  # used when the dashboard does not give a severity
MAX_SNAP_M = 2000.0   # a reported point further than this from any road is refused


class RyanEngineError(RuntimeError):
    """Ryan's code is missing or cannot be used."""


def load_ryan(repo: str) -> None:
    """Make Ryan's packages importable from the folder named in RYAN_REPO."""
    if not repo:
        raise RyanEngineError("ENGINE=ryan needs RYAN_REPO=<folder with Ryan's core/ and sim/>")
    root = Path(repo)
    if not (root / "core" / "strategies.py").exists() or not (root / "sim" / "engine.py").exists():
        raise RyanEngineError(f"RYAN_REPO={repo!r} has no core/strategies.py and sim/engine.py")
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))


# Full Bengaluru city road network (OpenStreetMap, via Ryan's loader). Approved for the default map.
CITY_BOX = {"north": 13.14, "south": 12.83, "east": 77.78, "west": 77.46}
# The earlier stations-area box (about 12,400 junctions), kept for comparison with older outputs.
STATIONS_AREA_BOX = {"north": 12.96, "south": 12.90, "east": 77.62, "west": 77.56}
OSM_BOX = CITY_BOX
DEFAULT_MAP_CACHE = Path(__file__).resolve().parents[3].parent / "maps-cache" / "city"
DEFAULT_STATIONS_CSV = Path(__file__).resolve().parents[3] / "data" / "stations.csv"
STATION_KIND_RYAN = {"hospital": "HOSPITAL", "fire": "FIRE", "police": "POLICE"}
STATION_UNIT_RYAN = {"hospital": "AMBULANCE", "fire": "FIRE_ENGINE", "police": "POLICE_CAR"}


def _osm_graph(cache_dir: Path) -> Any:
    """Ryan's road graph for the city box: loaded once per process, then from the cache."""
    from sim.loader import BoundingBox, load_road_graph
    cache_dir.mkdir(parents=True, exist_ok=True)
    return load_road_graph(BoundingBox(**OSM_BOX), data_dir=cache_dir)


def _stations_from_csv(csv_path: Path, graph: Any) -> list:
    """Ryan's PlacedStation list from data/stations.csv (columns station_id,name,type,lat,lon,units)."""
    import csv
    from core.incident import StationKind
    from core.vehicles import UnitType
    from sim.fleet import PlacedStation, StationSpec
    placed = []
    with csv_path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if tuple(reader.fieldnames or ()) != ("station_id", "name", "type", "lat", "lon", "units"):
            raise RyanEngineError(f"{csv_path.name}: unexpected columns {reader.fieldnames}")
        for row in reader:
            kind = row["type"].strip()
            if kind not in STATION_KIND_RYAN:
                raise RyanEngineError(f"station {row['station_id']}: unknown type {kind!r}")
            spec = StationSpec(
                name=row["name"].strip(), kind=StationKind[STATION_KIND_RYAN[kind]],
                position=(0.0, 0.0),  # unused: placed from the station's own coordinates
                unit_type=UnitType[STATION_UNIT_RYAN[kind]], count=int(row["units"]),
                call_sign_prefix=f"S{row['station_id']}")
            placed.append(PlacedStation(spec, graph.nearest_node(float(row["lat"]), float(row["lon"]))))
    if not placed:
        raise RyanEngineError(f"{csv_path.name} has no stations")
    return placed


def _ryan_graph(grid: SyntheticRoadGraph, Edge: Any, RoadGraph: Any) -> Any:
    """Copy Macario's grid into Ryan's RoadGraph (same nodes, same roads, both directions)."""
    graph = RoadGraph()
    for node, (lat, lon) in grid.pos.items():
        graph.add_node(node, lat, lon)
    for u, nbrs in grid.adj.items():
        for v, (length_m, base_s) in nbrs.items():
            u_lat, u_lon = grid.pos[u]
            v_lat, v_lon = grid.pos[v]
            graph.add_edge(Edge(u, v, 0, length_m, base_s, u_lat, u_lon, v_lat, v_lon))
    return graph


def nearest_k_smart(smart: Any, position: Any, k: int) -> Any:
    """Ryan's SmartStrategy, offered only the k nearest suitable idle units (straight line).

    With a city-wide fleet (hundreds of units) Ryan's SmartStrategy would run one route search per
    idle unit of the right type for every incident. This wrapper keeps Ryan's own candidate rule
    (idle, can handle the type), keeps the k nearest by straight-line distance, and passes that
    shortlist, still in unit-id order, to Ryan's SmartStrategy unchanged. If none of the k can
    reach the incident, it asks again with every candidate. When a type has k or fewer idle units
    the shortlist is the full list, so the 9-station fleet behaves exactly as before.
    """
    from core.exceptions import NoUnitAvailableError
    from core.geo import haversine_m as ryan_haversine
    from core.strategies import DispatchStrategy

    class NearestKSmart(DispatchStrategy):
        def __init__(self) -> None:
            self.inner, self.k = smart, int(k)

        def choose_unit(self, incident, idle_units, router, traffic):
            candidates = self._candidates(incident, idle_units)        # Ryan's rule, id order
            if len(candidates) <= self.k:
                return self.inner.choose_unit(incident, candidates, router, traffic)
            near = sorted(candidates, key=lambda u: (ryan_haversine(*position(u.current_node),
                                                                    incident.lat, incident.lon), u.unit_id))
            shortlist = sorted(near[:self.k], key=lambda u: u.unit_id)
            try:
                return self.inner.choose_unit(incident, shortlist, router, traffic)
            except NoUnitAvailableError:
                return self.inner.choose_unit(incident, candidates, router, traffic)

    return NearestKSmart()


_ALT_BUILD_ERROR: list[str] = [""]   # last reason the ALT index was not built (empty when it was)


def build_ryan_engine(strategy: str = "smart", seed: int = 1, rate_per_hour: float = 6.0,
                      ryan_repo: str = "", map_source: str = "osm",
                      map_cache: str | Path | None = None,
                      stations_csv: str | Path | None = None, use_alt: bool = True,
                      smart_shortlist: int = 10,
                      **_ignored: Any) -> "RyanEngineAdapter":
    """Build Ryan's engine on the shared map (default) or the synthetic grid (map_source="grid")."""
    if rate_per_hour <= 0:
        raise ValueError("rate_per_hour must be above 0 for Ryan's generator")
    if map_source not in ("osm", "grid"):
        raise ValueError(f"map_source must be 'osm' or 'grid', got {map_source!r}")
    load_ryan(ryan_repo)
    from core.manager import DispatchManager
    from core.scheduling import PriorityPolicy
    from core.strategies import NaiveStrategy, SmartStrategy
    from sim.engine import SimulationEngine
    from sim.fleet import build_fleet, place_stations
    from sim.generator import GeneratorConfig, IncidentGenerator
    from sim.road_graph import Edge, RoadGraph
    from sim.routing import astar
    from sim.traffic import TrafficModel

    alt_index = None
    if map_source == "osm":
        cache = Path(map_cache) if map_cache else DEFAULT_MAP_CACHE
        graph = _osm_graph(cache)
        graph_index.attach(graph)   # k-d tree for nearest junctions
        if use_alt:
            # ALT landmark index (built once, cached in maps-cache/alt). If it cannot be built,
            # the router below simply uses Ryan's astar().
            try:
                alt_index = alt.build_index(graph, cache_dir=cache.parent / "alt")
            except alt.ALTError as exc:
                alt_index = None
                _ALT_BUILD_ERROR[0] = str(exc)
    else:
        grid = SyntheticRoadGraph()
        graph = _ryan_graph(grid, Edge, RoadGraph)
    traffic = TrafficModel(graph, _traffic_rng(seed))
    router = alt.RouterWithFallback(graph, alt_index, astar)   # Ryan's Router signature
    if strategy == "naive":
        chooser = NaiveStrategy(position=graph.position)
    elif strategy == "smart":
        chooser = SmartStrategy()
        if smart_shortlist and smart_shortlist > 0:
            chooser = nearest_k_smart(chooser, graph.position, smart_shortlist)
    else:
        raise ValueError(f"strategy must be 'naive' or 'smart', got {strategy!r}")
    manager = DispatchManager(policy=PriorityPolicy(), strategy=chooser, router=router,
                              traffic=traffic)
    if map_source == "osm":
        placed = _stations_from_csv(Path(stations_csv) if stations_csv else DEFAULT_STATIONS_CSV, graph)
    else:
        placed = place_stations(graph)
    units, station_nodes = build_fleet(placed)
    for unit in units:
        manager.add_unit(unit)
    ids = itertools.count(1)
    config = GeneratorConfig(base_rate_per_hour=rate_per_hour, peak_rate_per_hour=rate_per_hour)
    feed = _IncidentFeed(IncidentGenerator(graph, seed, config=config, next_id=lambda: next(ids)))
    engine = SimulationEngine(graph, manager, traffic, feed, router, station_nodes)
    adapter = RyanEngineAdapter(engine=engine, graph=graph, traffic=traffic, placed=placed,
                                strategy=strategy, ids=ids, map_source=map_source, feed=feed)
    adapter._router = router
    return adapter


def _traffic_rng(seed: int) -> Any:
    """The random stream for traffic jams: child 2 of the seed, so jams never copy the incident arrivals.

    Same formula as traffic_rng in Ryan's scripts/run_headless.py at the current engine version,
    where sim.traffic does not provide it.
    """
    import numpy as np
    return np.random.default_rng(np.random.SeedSequence(seed, spawn_key=(2,)))


class _IncidentFeed:
    """The engine's incident source: the generator's incidents plus the ones the dashboard reports.

    Ryan's engine takes incidents only from its source, and its DispatchRecord does not store the
    junction of an incident, so the feed also remembers the junction of every incident it hands over.
    """

    def __init__(self, generator: Any) -> None:
        self._generator = generator
        self._lock = threading.Lock()
        self._pending: list[Any] = []
        self._nodes: dict[int, int] = {}

    def add(self, incident: Any) -> int:
        """Queue an incident reported from the dashboard; the engine takes it on its next tick."""
        with self._lock:
            self._pending.append(incident)
            self._nodes[incident.id] = incident.node_id
        return incident.id

    def generate_until(self, until_s: float) -> list[Any]:
        """Return the generated and reported incidents due before ``until_s`` (engine step 2)."""
        generated = self._generator.generate_until(until_s)
        with self._lock:
            due = [i for i in self._pending if i.reported_at < until_s]
            self._pending = [i for i in self._pending if i.reported_at >= until_s]
            for incident in generated:
                self._nodes[incident.id] = incident.node_id
        return sorted(generated + due, key=lambda i: i.reported_at)

    def service_time_s(self, incident: Any) -> float:
        return self._generator.service_time_s(incident)

    def node_of(self, incident_id: int) -> int:
        """The junction an incident happened at."""
        with self._lock:
            return self._nodes[incident_id]


def _remaining_edges(planned, node_id):
    """The part of a planned route (nodes, edges) still ahead of ``node_id``, or None if it is off the route."""
    if planned is None:
        return None
    nodes, edges = planned
    try:
        i = nodes.index(node_id)
    except ValueError:
        return None
    return edges[i:]


class RyanEngineAdapter:
    """Ryan's SimulationEngine with the server's contract (tick, snapshot, report, ...)."""

    def __init__(self, engine: Any, graph: Any, traffic: Any, placed: list,
                 strategy: str, ids: Any, map_source: str = "osm", feed: Any = None) -> None:
        self.map_source = map_source
        self._engine = engine
        self._feed = feed
        self._graph = graph
        self._traffic = traffic
        self._placed = placed
        self.strategy = strategy
        self._ids = ids
        self._incident_cls, self._type_cls = self._ryan_types()
        # Incidents this adapter reported: id -> (dashboard type name, lat, lon, severity).
        self._reported: dict[int, dict] = {}

    @staticmethod
    def _ryan_types() -> tuple[Any, Any]:
        from core.incident import Incident, IncidentType
        return Incident, IncidentType

    @property
    def now_s(self) -> float:
        return self._engine.now_s

    def tick(self, dt: float) -> None:
        if dt < 0:
            raise ValueError("dt must be >= 0")
        self._engine.tick(dt)

    def report(self, lat: float, lon: float, type_name: str = "cardiac",
               severity: int | None = None) -> int:
        """Report an incident at the junction nearest the point; returns its id."""
        if type_name not in INCIDENT_MAP:
            raise ValueError(f"unknown incident type {type_name!r}; "
                             f"expected one of {sorted(INCIDENT_MAP)}")
        node = self._graph.nearest_node(lat, lon)
        node_lat, node_lon = self._graph.position(node)
        # The map is a small area. A point far from every road would otherwise be
        # silently moved to the nearest junction, which can be kilometres away.
        gap_m = haversine_m((lat, lon), (node_lat, node_lon))
        if gap_m > MAX_SNAP_M:
            raise ValueError(f"point is {gap_m / 1000:.1f} km from the simulated road network "
                             f"(limit {MAX_SNAP_M / 1000:.0f} km)")
        sev = DEFAULT_SEVERITY if severity is None else severity
        incident = self._incident_cls(
            id=next(self._ids),
            type=self._type_cls[INCIDENT_MAP[type_name]],
            severity=sev,
            node_id=node, lat=node_lat, lon=node_lon, reported_at=self.now_s,
        )
        incident_id = self._feed.add(incident)
        self._reported[incident_id] = {"type": type_name, "severity": sev, "node": node,
                                       "lat": node_lat, "lon": node_lon,
                                       "reported_at": self.now_s}
        return incident_id

    def add_jam(self, lat: float, lon: float, factor: float = 4.0,
                minutes: float = 15) -> tuple[int, int]:
        """Jam the road nearest the point, both directions, for ``minutes`` simulated minutes."""
        if minutes <= 0:
            raise ValueError("minutes must be above 0")
        u = self._graph.nearest_node(lat, lon)
        nbrs = self._graph.neighbours(u)
        if not nbrs:
            raise ValueError("no road leaves the junction nearest that point")
        edge = min(nbrs, key=lambda e: haversine_m(self._graph.position(e.v), (lat, lon)))
        self._traffic.add_jam(edge.u, edge.v, edge.key, factor, minutes * 60.0)
        if self._graph.has_edge(edge.v, edge.u, edge.key):
            self._traffic.add_jam(edge.v, edge.u, edge.key, factor, minutes * 60.0)
        return edge.u, edge.v

    def records(self) -> list[dict]:
        out = []
        for r in self._engine.records():
            lat, lon = self._graph.position(self._feed.node_of(r.incident_id))
            out.append({
                "incident_id": r.incident_id, "unit_id": r.unit_id,
                "incident_type": INCIDENT_NAME[r.incident_type.value], "severity": r.severity,
                "reported_at": r.reported_at, "assigned_at": r.assigned_at,
                "arrived_at": r.arrived_at, "completed_at": r.completed_at,
                "planned_drive_s": r.planned_drive_s, "lat": lat, "lon": lon,
            })
        return out

    def response_times(self) -> list[float]:
        return list(self._engine.response_times())

    def _coords(self, edges: list) -> list[list[float]]:
        """Lat/lon points along a list of Ryan's Edge objects."""
        if not edges:
            return []
        points = [list(self._graph.position(edges[0].u))]
        points += [list(self._graph.position(e.v)) for e in edges]
        return points

    def _congested(self) -> list[dict]:
        """Roads with a live jam, read from Ryan's TrafficModel (only the jammed roads are visited).

        Ryan's model keeps its jams in a snapshot keyed by (u, v, key). Reading that snapshot costs
        time proportional to the number of jams, not to the number of roads, which matters on the
        city graph (about 500,000 road segments). Peak-hour slowdown applies to every road at once
        and is not drawn per segment. Falls back to a full scan if the traffic model has no snapshot.
        """
        snapshot = getattr(self._traffic, "_snapshot", None)
        jams = getattr(snapshot, "jams", None)
        if jams is None:
            return self._congested_full_scan()
        now = snapshot.now_s
        out = []
        for (u, v, key), (_factor, end_s) in list(jams.items()):
            if end_s <= now:
                continue  # expired; the model drops it on its next update
            factor = self._traffic.congestion_factor(_EdgeKey(u, v, key))
            if math.isfinite(factor) and factor > 1.0:
                out.append({"coords": [list(self._graph.position(u)), list(self._graph.position(v))],
                            "factor": round(factor, 2)})
        return out

    def _congested_full_scan(self) -> list[dict]:
        """Every road whose live congestion factor is above 1 (used only without a traffic snapshot)."""
        out = []
        for u in self._graph.node_ids():
            for edge in self._graph.neighbours(u):
                factor = self._traffic.congestion_factor(edge)
                if factor > 1.0:
                    out.append({"coords": self._coords([edge]), "factor": round(factor, 2)})
        return out

    def _traffic_signature(self) -> tuple | None:
        """Everything a route depends on in the traffic model: rush factor, jams and floods."""
        snapshot = getattr(self._traffic, "_snapshot", None)
        if snapshot is None:
            return None
        return (snapshot.rush_factor, tuple(sorted(snapshot.jams.items())),
                tuple(sorted(snapshot.floods.items())))

    def _routes(self, snap: Any, incident_nodes: dict[int, int]) -> list[dict]:
        """The route of each unit driving to an incident (Ryan's A* with live traffic).

        A unit's route is searched once, when its target changes or the traffic state changes.
        While the unit drives, the route is served from its current junction onward: the rest of
        an optimal route is still optimal on the same traffic, so the cost is exact and only the
        path can differ from a fresh search, and only on equal-cost ties. This avoids one A* search
        per junction crossed, which was the dominant cost of a snapshot on the city graph.
        """
        from core.exceptions import RouteNotFoundError  # Ryan's routing goes through self._router
        signature = self._traffic_signature()
        if signature is None or signature != getattr(self, "_route_signature", None):
            self._route_cache = {}
            self._route_signature = signature
        cache = self._route_cache
        out = []
        live = set()
        for unit in snap.units:
            if unit.status.value != "EN_ROUTE" or unit.incident_id not in incident_nodes:
                continue
            target = incident_nodes[unit.incident_id]
            key = (unit.unit_id, target)
            live.add(key)
            edges = _remaining_edges(cache.get(key), unit.node_id) if key in cache else None
            if edges is None and not (key in cache and cache[key] is None):
                # No usable planned route for this junction: search from here.
                try:
                    route = self._router(unit.node_id, target, self._traffic)
                    self.route_searches = getattr(self, "route_searches", 0) + 1
                    cache[key] = (list(route.nodes), list(route.edges))
                except RouteNotFoundError:
                    cache[key] = None
                edges = _remaining_edges(cache[key], unit.node_id)
            if edges is not None:
                out.append({"unit_id": unit.unit_id, "coords": self._coords(edges)})
        for key in list(cache):
            if key not in live:
                del cache[key]
        return out

    def snapshot(self) -> dict:
        """The dashboard snapshot (app/sim/snapshot.py), built from Ryan's EngineSnapshot."""
        snap = self._engine.snapshot()
        units = [{
            "id": u.unit_id, "type": UNIT_TYPE_NAME[u.unit_type.value],
            "status": UNIT_STATUS_NAME[u.status.value], "lat": u.lat, "lon": u.lon,
            "incident_id": u.incident_id,
        } for u in snap.units]
        incidents = []
        dispatched_ids = set()
        incident_nodes: dict[int, int] = {}
        for r in self._engine.records():
            dispatched_ids.add(r.incident_id)
            incident_nodes[r.incident_id] = self._feed.node_of(r.incident_id)
            if r.completed_at is not None:
                continue  # closed incidents are not shown, as in the fake engine
            status = "on_scene" if r.arrived_at is not None else "assigned"
            lat, lon = self._graph.position(self._feed.node_of(r.incident_id))
            # ETA = planned drive time from dispatch, counted down to arrival (Ryan's own estimate).
            eta_s = 0.0 if r.arrived_at is not None else max(
                0.0, r.assigned_at + r.planned_drive_s - snap.now_s)
            incidents.append({
                "id": r.incident_id, "type": INCIDENT_NAME[r.incident_type.value],
                "severity": r.severity, "status": status, "lat": lat, "lon": lon,
                "reported_at": round(r.reported_at, 1), "unit_id": r.unit_id,
                "eta_s": round(eta_s, 1),
            })
        # Reported but not yet dispatched: still waiting for a free unit.
        for incident_id, info in self._reported.items():
            if incident_id in dispatched_ids:
                continue
            incidents.append({
                "id": incident_id, "type": info["type"], "severity": info["severity"],
                "status": "waiting", "lat": info["lat"], "lon": info["lon"],
                "reported_at": round(info["reported_at"], 1), "unit_id": None, "eta_s": None,
            })
        times = self._engine.response_times()
        busy = sum(1 for u in snap.units if u.status.value != "IDLE")
        stations = [{
            "id": i, "name": p.spec.name, "type": STATION_KIND_NAME[p.spec.kind.value],
            "lat": self._graph.position(p.node_id)[0], "lon": self._graph.position(p.node_id)[1],
        } for i, p in enumerate(self._placed, start=1)]
        return {
            "sim_time": round(snap.now_s, 1),
            "speed": 1.0, "paused": False,          # the server overrides these
            "strategy": self.strategy,
            "stations": stations,
            "units": units,
            "incidents": incidents,
            "routes": self._routes(snap, incident_nodes), "congested": self._congested(),
            "signals": [],
            "kpis": {
                "avg_response_min": round(mean(times) / 60, 2) if times else 0.0,
                "units_busy": busy,
                "incidents_waiting": snap.queue_length,
                "closed": snap.completed,
            },
            "engine": "ryan",
            "corridor": [],
            "reroutes": snap.reroutes,
        }
