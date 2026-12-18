# backend/app/fake_engine.py   (owner: Macario)
"""FakeEngine: a DEVELOPMENT STAND-IN for Ryan's engine. It is not Ryan's engine.

It exists so the API, the dashboard and the tests can be built and demonstrated before
Ryan's app/sim/engine.py is merged. It has the same public methods and returns the same
snapshot shape (see app/sim/snapshot.py), and it really uses Macario's entities and
traffic model, so units move along roads, slow down in jams and wait at red lights.

What is deliberately simple here (Ryan's engine does these properly):
  * the road network is a SYNTHETIC grid over the Jayanagar area, not OpenStreetMap;
  * routing is a plain Dijkstra on travel time (no A*, no ML ETA);
  * "naive" = nearest free unit by straight-line distance, first come first served;
    "smart" = highest severity first, unit with the shortest travel time, re-routing
    around new jams, and a green corridor ahead of en-route units;
  * incident types, severities and scene times are made-up illustrative values;
  * nothing is written to a database (db is accepted and ignored).
"""
from __future__ import annotations

import asyncio
import csv
import heapq
import math
import random
from pathlib import Path
from statistics import mean
from typing import Awaitable, Callable

from app.sim.entities import Incident, Station, Vehicle, make_vehicle
from app.sim.traffic import TrafficModel, corridor_nodes

# Synthetic grid over Jayanagar, Bengaluru (south-west corner and size).
GRID_SW = (12.9150, 77.5750)
GRID_ROWS, GRID_COLS = 14, 14
GRID_STEP = (0.0022, 0.0020)              # degrees: about 245 m north-south, 217 m east-west
FREE_FLOW_MPS = 30 / 3.6                  # 30 km/h city free-flow speed
MAX_SUBSTEP_S = 5.0                       # big ticks are split so units never skip events
MAX_SNAP_M = 2000.0                       # clicks further than this from any road are refused

# Illustrative incident mix: type -> (unit type, min severity, max severity, weight).
INCIDENT_TYPES: dict[str, tuple[str, int, int, float]] = {
    "cardiac": ("ambulance", 4, 5, 3.0),
    "accident": ("ambulance", 2, 5, 3.0),
    "fall": ("ambulance", 1, 3, 2.0),
    "fire": ("fire_engine", 3, 5, 1.0),
    "gas_leak": ("fire_engine", 2, 4, 0.5),
    "theft": ("patrol_car", 1, 3, 2.0),
    "assault": ("patrol_car", 3, 5, 1.5),
}
SCENE_TIME_S = (480.0, 1200.0)            # illustrative 8-20 minutes on scene


def haversine_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    (lat1, lon1), (lat2, lon2) = a, b
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


class SyntheticRoadGraph:
    """A grid of two-way roads with the same interface as Ryan's RoadGraph.

    pos[node] = (lat, lon); adj[u][v] = (length_m, base_s). SYNTHETIC: not real streets.
    """

    def __init__(self, rows: int = GRID_ROWS, cols: int = GRID_COLS) -> None:
        self.pos: dict[int, tuple[float, float]] = {}
        self.adj: dict[int, dict[int, tuple[float, float]]] = {}
        self.traffic: TrafficModel | None = None      # set by the engine
        for r in range(rows):
            for c in range(cols):
                self.pos[r * cols + c] = (round(GRID_SW[0] + r * GRID_STEP[0], 6),
                                          round(GRID_SW[1] + c * GRID_STEP[1], 6))
                self.adj[r * cols + c] = {}
        for r in range(rows):
            for c in range(cols):
                u = r * cols + c
                for dr, dc in ((0, 1), (1, 0)):
                    if r + dr < rows and c + dc < cols:
                        v = (r + dr) * cols + (c + dc)
                        length = haversine_m(self.pos[u], self.pos[v])
                        self.adj[u][v] = self.adj[v][u] = (length, length / FREE_FLOW_MPS)

    def neighbours(self, u: int) -> list[int]:
        return list(self.adj[u])

    def weight(self, u: int, v: int, t: float, factor: float) -> float:
        """Travel time of road (u, v) at time t for a vehicle with this speed factor."""
        c = self.traffic.congestion(u, v, t) if self.traffic else 1.0
        return self.adj[u][v][1] * factor * c

    def nearest_node(self, lat: float, lon: float) -> int:
        return min(self.pos, key=lambda n: haversine_m(self.pos[n], (lat, lon)))


def dijkstra(graph: SyntheticRoadGraph, src: int, dst: int, t: float,
             factor: float) -> tuple[list[int], float]:
    """Fastest path by current travel time. Raises ValueError if dst can't be reached."""
    dist, prev = {src: 0.0}, {}
    heap = [(0.0, src)]
    while heap:
        d, u = heapq.heappop(heap)
        if u == dst:
            break
        if d > dist[u]:
            continue
        for v in graph.adj[u]:
            nd = d + graph.weight(u, v, t, factor)
            if nd < dist.get(v, math.inf):
                dist[v], prev[v] = nd, u
                heapq.heappush(heap, (nd, v))
    if dst not in dist:
        raise ValueError(f"no route from {src} to {dst}")
    path = [dst]
    while path[-1] != src:
        path.append(prev[path[-1]])
    return path[::-1], dist[dst]


def load_stations(csv_path: Path, graph: SyntheticRoadGraph) -> tuple[list[Station], list[Vehicle]]:
    """Read stations.csv (station_id,name,type,lat,lon,units) and create their vehicles."""
    stations: list[Station] = []
    vehicles: list[Vehicle] = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            lat, lon = float(row["lat"]), float(row["lon"])
            s = Station(int(row["station_id"]), row["name"], row["type"], lat, lon,
                        graph.nearest_node(lat, lon))
            stations.append(s)
            n_units = int(row["units"])
            if n_units < 0:
                raise ValueError(f"station {s.station_id}: units must be >= 0")
            for _ in range(n_units):
                vehicles.append(make_vehicle(s.unit_type, len(vehicles) + 1, s.node_id))
    if not stations:
        raise ValueError(f"{csv_path} has no stations")
    return stations, vehicles


class FakeEngine:
    """Same public surface as Ryan's Engine; see app/adapters/contracts.py."""

    def __init__(self, strategy: str = "smart", seed: int = 1, rate_per_hour: float = 6.0,
                 start_hour: int = 8, day_type: str = "weekday",
                 data_dir: Path | str | None = None, tick_real_s: float = 1.0) -> None:
        if strategy not in ("naive", "smart"):
            raise ValueError(f"strategy must be 'naive' or 'smart', got {strategy!r}")
        if rate_per_hour < 0:
            raise ValueError("rate_per_hour must be >= 0")
        if not 0 <= start_hour <= 23:
            raise ValueError("start_hour must be 0-23")
        if tick_real_s <= 0:
            raise ValueError("tick_real_s must be > 0")
        data_dir = Path(data_dir) if data_dir else Path(__file__).resolve().parents[2] / "data"
        self.strategy, self.seed, self.day_type = strategy, seed, day_type
        self.rng = random.Random(seed)
        self.graph = SyntheticRoadGraph()
        self.traffic = TrafficModel(self.graph, seed=seed, day_type=day_type)
        self.graph.traffic = self.traffic
        self.stations, self.vehicles = load_stations(data_dir / "stations.csv", self.graph)
        self.sim_time: float = start_hour * 3600.0
        self.trip_log: list[dict] = []
        self.incidents: dict[int, Incident] = {}
        self.rate_per_hour = rate_per_hour
        self.accepting = True
        self.paused = False
        self.speed = 10.0
        self.tick_real_s = tick_real_s
        self.reroutes = 0
        self._pending_reroute: set[int] = set()
        self._next_id = 1
        self._scene_until: dict[int, float] = {}          # unit_id -> time it leaves the scene
        self._dispatch_info: dict[int, dict] = {}          # unit_id -> facts at dispatch
        self._response_s: list[float] = []
        self._next_arrival = self.sim_time + self._gap()
        self.traffic.update(self.sim_time)

    # ------------------------------------------------------------------ public API
    def tick(self, dt: float) -> None:
        """Advance the world by dt simulated seconds (split into small steps)."""
        if dt < 0:
            raise ValueError("dt must be >= 0")
        while dt > 1e-9:
            step = min(dt, MAX_SUBSTEP_S)
            self._step(step)
            dt -= step

    async def run(self, on_tick: Callable[[dict], Awaitable[None]]) -> None:
        """Forever: advance speed * tick_real_s sim seconds, then send a snapshot."""
        while True:
            if not self.paused:
                self.tick(self.speed * self.tick_real_s)
            await on_tick(self.snapshot())
            await asyncio.sleep(self.tick_real_s)

    def drain(self, dt: float = 10.0, max_sim_s: float = 6 * 3600) -> None:
        """Stop new incidents and run until every incident is closed and every unit is home."""
        self.accepting = False
        end = self.sim_time + max_sim_s
        while self.sim_time < end and (
                any(i.status != "closed" for i in self.incidents.values())
                or any(v.status != "idle" for v in self.vehicles)):
            self.tick(dt)

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    def set_speed(self, x: float) -> None:
        x = float(x)
        if not 0 < x <= 600:
            raise ValueError("speed must be in (0, 600] sim seconds per real second")
        self.speed = x

    def add_incident(self, lat: float, lon: float, type_name: str = "cardiac",
                     severity: int | None = None) -> int:
        """Report an incident at a map point; returns its id."""
        if type_name not in INCIDENT_TYPES:
            raise ValueError(f"unknown incident type {type_name!r}; "
                             f"expected one of {sorted(INCIDENT_TYPES)}")
        node = self._snap(lat, lon)
        return self._create_incident(type_name, node, severity).incident_id

    def add_jam(self, lat: float, lon: float, factor: float = 4.0, minutes: float = 15) -> tuple[int, int]:
        """Jam the road nearest the point (both directions); returns the edge (u, v)."""
        u = self._snap(lat, lon)
        v = min(self.graph.adj[u],
                key=lambda n: haversine_m(self.graph.pos[n], (lat, lon)))
        self.traffic.add_jam(u, v, factor, minutes, self.sim_time)
        self.traffic.add_jam(v, u, factor, minutes, self.sim_time)
        return u, v

    # Ryan's names, as required by app/adapters/contracts.py.
    @property
    def now_s(self) -> float:
        return self.sim_time

    def report(self, lat: float, lon: float, type_name: str = "cardiac",
               severity: int | None = None) -> int:
        return self.add_incident(lat, lon, type_name, severity)

    def records(self) -> list[dict]:
        return list(self.trip_log)

    def response_times(self) -> list[float]:
        return list(self._response_s)

    def snapshot(self) -> dict:
        pos = self.graph.pos
        units, routes = [], []
        for v in self.vehicles:
            lat, lon = self._unit_position(v)
            units.append({"id": v.unit_id, "type": v.unit_type, "status": v.status,
                          "lat": lat, "lon": lon, "incident_id": v.incident_id})
            if v.status in ("en_route", "returning") and v.path_index < len(v.path) - 1:
                coords = [[lat, lon]] + [list(pos[n]) for n in v.path[v.path_index + 1:]]
                routes.append({"unit_id": v.unit_id, "coords": coords})
        busy = sum(1 for v in self.vehicles if v.status != "idle")
        return {
            "sim_time": round(self.sim_time, 1), "speed": self.speed, "paused": self.paused,
            "strategy": self.strategy,
            "stations": [{"id": s.station_id, "name": s.name, "type": s.type,
                          "lat": s.lat, "lon": s.lon} for s in self.stations],
            "units": units,
            "incidents": [{"id": i.incident_id, "type": i.type_name, "severity": i.severity,
                           "status": i.status, "lat": i.lat, "lon": i.lon}
                          for i in self.incidents.values() if i.status != "closed"],
            "routes": routes,
            "congested": [{"coords": [list(pos[u]), list(pos[v])], "factor": round(f, 2)}
                          for u, v, f in self.traffic.congested_edges(2.0)],
            "signals": [{"node": n, "lat": pos[n][0], "lon": pos[n][1], "state": st}
                        for n, st in self.traffic.signal_states()],
            "kpis": {"avg_response_min": round(mean(self._response_s) / 60, 2)
                     if self._response_s else 0.0,
                     "units_busy": busy,
                     "incidents_waiting": sum(1 for i in self.incidents.values()
                                              if i.status == "waiting"),
                     "closed": sum(1 for i in self.incidents.values() if i.status == "closed")},
            # extras beyond the contract (allowed; older dashboards ignore them)
            "engine": "fake",
            "corridor": sorted(n for n, s in self.traffic.signals.items() if s.override),
            "reroutes": self.reroutes,
        }

    # ------------------------------------------------------------------ one step
    def _step(self, dt: float) -> None:
        self.sim_time += dt
        changed = self.traffic.update(self.sim_time)
        self._spawn_incidents()
        if self.strategy == "smart":
            if changed:
                self._reroute(changed)
        self._dispatch()
        if self.strategy == "smart":
            self.traffic.preempt(corridor_nodes(self.graph, self.vehicles, self.traffic.signals))
        else:
            self.traffic.preempt([])
        for v in self.vehicles:
            self._move(v, dt)
        self._leave_scenes()

    def _gap(self) -> float:
        return math.inf if self.rate_per_hour == 0 else self.rng.expovariate(self.rate_per_hour / 3600)

    def _spawn_incidents(self) -> None:
        while self.accepting and self.sim_time >= self._next_arrival:
            names = list(INCIDENT_TYPES)
            name = self.rng.choices(names, weights=[INCIDENT_TYPES[n][3] for n in names])[0]
            node = self.rng.choice(list(self.graph.pos))
            self._create_incident(name, node, None, reported_at=self._next_arrival)
            self._next_arrival += self._gap()

    def _create_incident(self, type_name: str, node: int, severity: int | None,
                         reported_at: float | None = None) -> Incident:
        unit_type, lo, hi, _ = INCIDENT_TYPES[type_name]
        if severity is None:
            severity = self.rng.randint(lo, hi)
        lat, lon = self.graph.pos[node]
        inc = Incident(self._next_id, type_name, unit_type, int(severity), node, lat, lon,
                       self.sim_time if reported_at is None else reported_at)
        self.incidents[inc.incident_id] = inc
        self._next_id += 1
        return inc

    def _snap(self, lat: float, lon: float) -> int:
        node = self.graph.nearest_node(lat, lon)
        if haversine_m(self.graph.pos[node], (lat, lon)) > MAX_SNAP_M:
            raise ValueError("that point is outside the simulated area")
        return node

    # ------------------------------------------------------------------ dispatch
    def _dispatch(self) -> None:
        waiting = [i for i in self.incidents.values() if i.status == "waiting"]
        if self.strategy == "smart":
            waiting.sort(key=lambda i: (-i.severity, i.reported_at, i.incident_id))
        else:
            waiting.sort(key=lambda i: (i.reported_at, i.incident_id))
        for inc in waiting:
            free = [v for v in self.vehicles if v.is_free() and v.unit_type == inc.required_unit_type]
            if not free:
                continue
            if self.strategy == "smart":
                options = [(dijkstra(self.graph, v.current_node, inc.node_id, self.sim_time,
                                     v.speed_factor), v) for v in free]
                (path, eta), unit = min(options, key=lambda o: (o[0][1], o[1].unit_id))
            else:
                unit = min(free, key=lambda v: (haversine_m(self.graph.pos[v.current_node],
                                                            (inc.lat, inc.lon)), v.unit_id))
                path, eta = dijkstra(self.graph, unit.current_node, inc.node_id, self.sim_time,
                                     unit.speed_factor)
            unit.assign(inc.incident_id, path)
            inc.status, inc.assigned_at = "assigned", self.sim_time
            self._dispatch_info[unit.unit_id] = self._trip_features(unit, path, eta)

    def _trip_features(self, unit: Vehicle, path: list[int], eta: float) -> dict:
        """Only facts known at dispatch time (the trip-log contract)."""
        edges = list(zip(path, path[1:]))
        return {
            "route_km": round(sum(self.graph.adj[a][b][0] for a, b in edges) / 1000, 3),
            "n_junctions": max(0, len(path) - 2),
            "hour": int(self.sim_time // 3600) % 24,
            "is_weekend": int(self.day_type == "weekend"),
            "mean_congestion": round(mean(self.traffic.congestion(a, b, self.sim_time)
                                          for a, b in edges), 3) if edges else 1.0,
            "n_signals": sum(1 for n in path if n in self.traffic.signals),
            "unit_type": unit.unit_type,
            "astar_eta_s": round(eta, 1),       # fake engine: Dijkstra gives the same optimum
            "strategy": self.strategy, "seed": self.seed,
            "_dispatched_at": self.sim_time,
        }

    def _reroute(self, changed: set[tuple[int, int]]) -> None:
        """Smart strategy: mark en-route units whose remaining path uses a changed road.

        They are re-planned when they next reach a junction (see _move).
        """
        for v in self.vehicles:
            if v.status != "en_route":
                continue
            ahead = set(zip(v.path[v.path_index:], v.path[v.path_index + 1:]))
            if ahead & changed:
                self._pending_reroute.add(v.unit_id)

    def _replan_at_junction(self, v: Vehicle) -> None:
        """Re-plan a marked unit now that it stands at a junction (never mid-road)."""
        self._pending_reroute.discard(v.unit_id)
        new_path, _ = dijkstra(self.graph, v.current_node, v.path[-1], self.sim_time,
                               v.speed_factor)
        if new_path != v.path[v.path_index:]:
            v.path, v.path_index = new_path, 0
            self.reroutes += 1

    # ------------------------------------------------------------------ movement
    def _move(self, v: Vehicle, dt: float) -> None:
        if v.status not in ("en_route", "returning"):
            return
        while dt > 1e-9 and v.path_index < len(v.path) - 1:
            a, b = v.path[v.path_index], v.path[v.path_index + 1]
            if v.edge_time_left <= 0:
                if v.unit_id in self._pending_reroute and v.status == "en_route":
                    self._replan_at_junction(v)
                    a, b = v.path[v.path_index], v.path[v.path_index + 1]
                t_edge = (self.graph.weight(a, b, self.sim_time, v.speed_factor)
                          + self.traffic.signal_penalty(b, self.sim_time))
                v.edge_time_left = v.edge_time_total = t_edge
            used = min(dt, v.edge_time_left)
            v.edge_time_left -= used
            dt -= used
            if v.edge_time_left <= 1e-9:
                v.edge_time_left = 0.0
                v.path_index += 1
                v.current_node = b
        if v.path_index >= len(v.path) - 1:
            self._arrived(v)

    def _arrived(self, v: Vehicle) -> None:
        if v.status == "en_route":
            v.arrive()
            inc = self.incidents[v.incident_id]
            inc.status, inc.arrived_at = "on_scene", self.sim_time
            self._response_s.append(inc.arrived_at - inc.reported_at)
            info = self._dispatch_info.pop(v.unit_id)
            info["actual_eta_s"] = round(self.sim_time - info.pop("_dispatched_at"), 1)
            self.trip_log.append(info)
            self._scene_until[v.unit_id] = self.sim_time + self.rng.uniform(*SCENE_TIME_S)
        elif v.status == "returning":
            v.finish_return()

    def _leave_scenes(self) -> None:
        for v in self.vehicles:
            until = self._scene_until.get(v.unit_id)
            if v.status == "on_scene" and until is not None and self.sim_time >= until:
                self.incidents[v.incident_id].status = "closed"
                del self._scene_until[v.unit_id]
                path, _ = dijkstra(self.graph, v.current_node, v.home_node, self.sim_time,
                                   v.speed_factor)
                v.start_return(path)

    def _unit_position(self, v: Vehicle) -> tuple[float, float]:
        """Interpolated position along the current road, as (lat, lon)."""
        here = self.graph.pos[v.current_node]
        if v.status in ("en_route", "returning") and v.path_index < len(v.path) - 1 \
                and v.edge_time_total > 0:
            nxt = self.graph.pos[v.path[v.path_index + 1]]
            f = 1 - v.edge_time_left / v.edge_time_total
            return (round(here[0] + f * (nxt[0] - here[0]), 6),
                    round(here[1] + f * (nxt[1] - here[1]), 6))
        return here


def build_engine(strategy: str = "smart", seed: int = 1, db: bool = False,
                 rate_per_hour: float = 6.0, start_hour: int = 8, day_type: str = "weekday",
                 use_ml: bool = False, data_dir: Path | str | None = None,
                 tick_real_s: float = 1.0) -> FakeEngine:
    """Same signature as Ryan's build_engine (plus data_dir and tick_real_s).

    db and use_ml are accepted for compatibility and ignored: the fake engine never
    touches a database or an ML model.
    """
    return FakeEngine(strategy=strategy, seed=seed, rate_per_hour=rate_per_hour,
                      start_hour=start_hour, day_type=day_type, data_dir=data_dir,
                      tick_real_s=tick_real_s)
