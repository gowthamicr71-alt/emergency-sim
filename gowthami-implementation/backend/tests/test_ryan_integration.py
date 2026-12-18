# Runs Ryan's real SimulationEngine with Gowthami's adapters on a small synthetic grid.
# Skipped unless RYAN_REPO points at the folder that contains core/ and sim/ (his emergency-sim zip).
import math
import os
import sys
from pathlib import Path

import pytest

RYAN_REPO = os.environ.get("RYAN_REPO", "")
pytestmark = pytest.mark.skipif(
    not (RYAN_REPO and (Path(RYAN_REPO) / "core" / "strategies.py").exists()),
    reason="set RYAN_REPO to the folder containing Ryan's core/ and sim/",
)


def _build(seed: int, hours: float):
    sys.path.insert(0, RYAN_REPO)
    from core.geo import haversine_m
    from core.scheduling import PriorityPolicy
    from core.strategies import SmartStrategy
    from core.manager import DispatchManager
    from sim.engine import SimulationEngine
    from sim.fleet import build_fleet, place_stations
    from sim.generator import IncidentGenerator
    from sim.road_graph import Edge, RoadGraph
    from sim.routing import astar
    import sim.traffic as ryan_traffic
    from sim.traffic import TrafficModel
    from app.integration.ryan_runner import ryan_traffic_rng

    n = 8
    graph = RoadGraph()
    for r in range(n):
        for c in range(n):
            graph.add_node(r * n + c + 1, 12.90 + r * 0.002, 77.48 + c * 0.002)
    for r in range(n):
        for c in range(n):
            a = r * n + c + 1
            for dr, dc in ((0, 1), (1, 0)):
                rr, cc = r + dr, c + dc
                if rr < n and cc < n:
                    b = rr * n + cc + 1
                    for u, v in ((a, b), (b, a)):
                        ul = graph.position(u)
                        vl = graph.position(v)
                        length = haversine_m(ul[0], ul[1], vl[0], vl[1])
                        graph.add_edge(Edge(u, v, 0, length, length / 11.0, ul[0], ul[1], vl[0], vl[1]))

    traffic = TrafficModel(graph, ryan_traffic_rng(ryan_traffic, seed))
    router = lambda s, d, t: astar(graph, s, d, t)  # noqa: E731
    from app.integration.ryan_adapter import RyanEtaPredictor, TripLogRecorder

    predictor = RyanEtaPredictor(graph=graph, traffic=traffic)
    manager = DispatchManager(
        policy=PriorityPolicy(), strategy=SmartStrategy(eta_predictor=predictor),
        router=router, traffic=traffic,
    )
    units, station_nodes = build_fleet(place_stations(graph))
    for unit in units:
        manager.add_unit(unit)
    recorder = TripLogRecorder()
    engine = SimulationEngine(
        graph, manager, traffic, IncidentGenerator(graph, seed=seed), router,
        station_nodes, recorder=recorder,
    )
    for _ in range(int(hours * 3600 / 5)):
        engine.tick(5.0)
    return engine, recorder, predictor


def test_engine_runs_with_gowthami_adapters():
    engine, recorder, predictor = _build(seed=11, hours=2.0)
    done = [r for r in recorder.rows.values() if r["arrived_at"] is not None]
    assert done, "no dispatch arrived in two simulated hours"
    for row in done:
        assert row["arrived_at"] >= row["reported_at"]
        assert math.isfinite(row["response_time_s"])
    # The engine finishing without an exception is the point; fallbacks are reported, not hidden.
    print("ETA fallbacks used:", predictor.fallbacks, "arrivals:", len(done))


def test_hook_returns_finite_seconds_for_real_units():
    from app.integration.ryan_adapter import RyanEtaPredictor
    engine, recorder, predictor = _build(seed=3, hours=0.5)
    assert isinstance(predictor, RyanEtaPredictor)
    assert all(math.isfinite(r["planned_drive_s"]) for r in recorder.rows.values())
