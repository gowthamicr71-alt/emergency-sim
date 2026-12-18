"""Ryan's SimulationEngine behind the server contract.

The first test always runs. The rest need RYAN_REPO to name the folder that contains Ryan's
core/ and sim/, and are skipped otherwise.
"""
import os

import pytest

from app.adapters.contracts import check_engine
from app.adapters.ryan_engine import DEFAULT_MAP_CACHE, RyanEngineError, _remaining_edges, build_ryan_engine
from app.sim.snapshot import validate_snapshot

RYAN_REPO = os.environ.get("RYAN_REPO", "").strip()
needs_ryan = pytest.mark.skipif(
    not RYAN_REPO or not os.path.exists(os.path.join(RYAN_REPO, "core", "strategies.py")),
    reason="set RYAN_REPO to the folder that contains Ryan's core/ and sim/",
)
# These tests build the engine on the real city graph. Without the cached graph Ryan's loader would download it
# from OpenStreetMap (Overpass), so skip instead: a test run must never make that network call.
needs_map = pytest.mark.skipif(
    not (DEFAULT_MAP_CACHE / "cache" / "graph.graphml").exists(),
    reason=f"no cached city graph at {DEFAULT_MAP_CACHE} (tests do not download the map)",
)


def test_missing_ryan_repo_is_a_clear_error():
    with pytest.raises(RyanEngineError, match="RYAN_REPO"):
        build_ryan_engine(strategy="smart", ryan_repo="")


@needs_ryan
@needs_map
@pytest.mark.parametrize("strategy", ["smart", "naive"])
def test_contract_and_snapshot_shape(strategy):
    e = build_ryan_engine(strategy=strategy, seed=4, rate_per_hour=20, ryan_repo=RYAN_REPO)
    check_engine(e)
    for _ in range(int(1.5 * 3600 / 10)):
        e.tick(10)
    snap = e.snapshot()
    validate_snapshot({**snap, "speed": 1.0, "paused": False})   # the dashboard contract
    assert snap["engine"] == "ryan" and snap["strategy"] == strategy
    assert snap["signals"] == []                                 # Ryan has no traffic signals
    assert isinstance(snap["routes"], list) and isinstance(snap["congested"], list)
    for route in snap["routes"]:                                 # every route is a real path
        assert len(route["coords"]) >= 2
    # The fleet is data/stations.csv: 9 stations, 18 units (not Ryan's default 12-unit layout).
    assert len(snap["units"]) == 18
    assert len(snap["stations"]) == 9


@needs_ryan
@needs_map
def test_dispatch_and_results_come_from_ryan():
    e = build_ryan_engine(strategy="smart", seed=2, rate_per_hour=12, ryan_repo=RYAN_REPO)
    new_id = e.report(12.9250, 77.5850, "fire", 5)
    assert isinstance(new_id, int)
    for _ in range(int(2 * 3600 / 10)):
        e.tick(10)
    done = [r for r in e.records() if r["arrived_at"] is not None]
    assert done, "no dispatch arrived in two simulated hours"
    assert all(r["arrived_at"] >= r["reported_at"] for r in done)
    assert e.response_times() and all(t >= 0 for t in e.response_times())


@needs_ryan
@needs_map
def test_jam_slows_the_road_in_ryans_traffic_model():
    eng = build_ryan_engine(strategy="smart", seed=2, rate_per_hour=6, ryan_repo=RYAN_REPO)
    u, v = eng.add_jam(12.9250, 77.5850, factor=4.0, minutes=15)
    assert u != v
    jammed = next(edge for edge in eng._graph.neighbours(u) if edge.v == v)
    assert eng._traffic.congestion_factor(jammed) >= 4.0


@needs_ryan
@needs_map
def test_bad_strategy_and_type_are_rejected():
    with pytest.raises(ValueError):
        build_ryan_engine(strategy="random", ryan_repo=RYAN_REPO)
    e = build_ryan_engine(strategy="smart", ryan_repo=RYAN_REPO)
    with pytest.raises(ValueError, match="unknown incident type"):
        e.report(12.925, 77.585, "volcano", 3)


@needs_ryan
@needs_map
def test_server_drives_ryan_engine_live():
    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    settings = Settings(engine="ryan", ryan_repo=RYAN_REPO, tick_real_s=0.05, sim_speed=600.0,
                        rate_per_hour=20)
    with TestClient(create_app(settings)) as client:       # start_loop defaults to True
        with client.websocket_connect("/ws") as ws:
            first = ws.receive_json()
            second = ws.receive_json()
        assert first["engine"] == "ryan" and second["sim_time"] >= first["sim_time"]
        r = client.post("/incidents", json={"lat": 12.925, "lon": 77.585, "type": "fire",
                                            "severity": 5})
        assert r.status_code == 201 and isinstance(r.json()["id"], int)
        assert client.post("/control", json={"action": "pause"}).status_code == 200


@needs_ryan
@needs_map
def test_reported_incidents_wait_until_dispatched():
    """Before the next tick nothing has a unit, so every reported incident is 'waiting'."""
    e = build_ryan_engine(strategy="smart", seed=3, rate_per_hour=0.001, ryan_repo=RYAN_REPO)
    for lat, lon in [(12.9250, 77.5850), (12.9300, 77.5900), (12.9350, 77.5800)]:
        e.report(lat, lon, "cardiac", 3)
    waiting = [i for i in e.snapshot()["incidents"] if i["status"] == "waiting"]
    assert len(waiting) == 3
    e.tick(1)
    statuses = {i["status"] for i in e.snapshot()["incidents"]}
    assert "waiting" not in statuses and statuses <= {"assigned", "on_scene"}


@needs_ryan
@needs_map
def test_point_far_from_the_road_network_is_refused():
    e = build_ryan_engine(strategy="smart", seed=3, rate_per_hour=0.001, ryan_repo=RYAN_REPO)
    with pytest.raises(ValueError, match="km from the simulated road network"):
        e.report(51.5074, -0.1278, "cardiac")       # London, not the simulated area


@needs_ryan
@needs_map
def test_jam_is_reported_as_congestion_with_its_factor():
    e = build_ryan_engine(strategy="smart", seed=3, rate_per_hour=0.001, ryan_repo=RYAN_REPO)
    e.add_jam(12.9301, 77.5838, factor=4.0, minutes=30)
    congested = e.snapshot()["congested"]
    assert congested, "a jam must show up as congested roads"
    assert all(c["factor"] > 1.0 and len(c["coords"]) == 2 for c in congested)
    assert any(abs(c["factor"] - 4.0) < 1e-9 for c in congested)


@needs_ryan
@needs_map
def test_unit_en_route_has_a_route_to_its_incident():
    e = build_ryan_engine(strategy="smart", seed=3, rate_per_hour=0.001, ryan_repo=RYAN_REPO)
    e.report(12.9390, 77.5900, "fire", 4)
    e.tick(1)
    snap = e.snapshot()
    en_route = [u for u in snap["units"] if u["status"] == "en_route"]
    assert en_route, "the dispatched unit should be driving"
    routed = {r["unit_id"] for r in snap["routes"]}
    assert {u["id"] for u in en_route} <= routed


@needs_ryan
def test_jam_index_matches_the_full_road_scan():
    """Visiting only the jammed roads gives the same congested list as scanning every road."""
    e = build_ryan_engine(strategy="smart", seed=3, rate_per_hour=0.001, ryan_repo=RYAN_REPO,
                          map_source="grid")
    e.add_jam(12.9301, 77.5838, factor=4.0, minutes=30)
    e.add_jam(12.9222, 77.5912, factor=2.5, minutes=30)
    indexed = {(tuple(map(tuple, c["coords"])), c["factor"]) for c in e._congested()}
    full = {(tuple(map(tuple, c["coords"])), c["factor"]) for c in e._congested_full_scan()}
    assert indexed == full and indexed


@needs_ryan
@needs_map
def test_nearest_junction_index_matches_ryans_scan():
    """The k-d tree picks the same junction as Ryan's brute-force scan (osm map, stations area)."""
    import random
    from sim.road_graph import haversine_m
    e = build_ryan_engine(strategy="smart", seed=3, rate_per_hour=0.001, ryan_repo=RYAN_REPO)
    graph = e._graph
    ids = list(graph.node_ids())
    rng = random.Random(7)
    for _ in range(25):
        lat, lon = 12.90 + 0.06 * rng.random(), 77.56 + 0.06 * rng.random()
        brute = min(ids, key=lambda n: haversine_m(lat, lon, *graph.position(n)))
        assert graph.nearest_node(lat, lon) == brute


@needs_ryan
@needs_map
def test_cached_routes_equal_fresh_searches_after_traffic_changes():
    """A route served from the cache is the route a fresh A* search gives on the same traffic."""
    from sim.routing import astar
    e = build_ryan_engine(strategy="smart", seed=3, rate_per_hour=0.001, ryan_repo=RYAN_REPO)
    e.report(12.9390, 77.5900, "fire", 4)
    e.tick(1)
    first = {r["unit_id"]: r["coords"] for r in e.snapshot()["routes"]}
    assert first, "a dispatched unit should have a route"
    again = {r["unit_id"]: r["coords"] for r in e.snapshot()["routes"]}
    assert first == again                                  # same traffic: served from the cache
    e.add_jam(12.9301, 77.5838, factor=4.0, minutes=30)    # traffic changes: cache is rebuilt
    snap = e.snapshot()
    after = {r["unit_id"]: r["coords"] for r in snap["routes"]}
    targets = {r.incident_id: e._feed.node_of(r.incident_id) for r in e._engine.records()}
    checked = 0
    for unit in e._engine.snapshot().units:
        if unit.status.value != "EN_ROUTE" or unit.incident_id not in targets:
            continue
        fresh = astar(e._graph, unit.node_id, targets[unit.incident_id], e._traffic)
        assert after[unit.unit_id] == e._coords(list(fresh.edges))
        checked += 1
    assert checked >= 1


@needs_ryan
@needs_map
def test_driving_unit_is_not_researched_on_every_junction():
    """While a unit drives along its planned route, snapshots do not run new searches."""
    e = build_ryan_engine(strategy="smart", seed=3, rate_per_hour=0.001, ryan_repo=RYAN_REPO)
    e.report(12.9390, 77.5900, "fire", 4)
    e.tick(1)
    e.snapshot()
    searches_after_dispatch = getattr(e, "route_searches", 0)
    assert searches_after_dispatch >= 1
    for _ in range(20):                      # ~20 simulated seconds: several junctions crossed
        e.tick(1)
        e.snapshot()
    assert getattr(e, "route_searches", 0) == searches_after_dispatch


@needs_ryan
@needs_map
def test_served_route_has_the_optimal_cost_from_the_units_current_junction():
    """The remaining part of a planned route costs the same as a fresh search from here."""
    from sim.routing import astar
    e = build_ryan_engine(strategy="smart", seed=3, rate_per_hour=0.001, ryan_repo=RYAN_REPO)
    e.report(12.9390, 77.5900, "fire", 4)
    e.tick(1)
    e.snapshot()
    e.tick(60)                               # the unit crosses several junctions
    targets = {r.incident_id: e._feed.node_of(r.incident_id) for r in e._engine.records()}
    checked = 0
    for unit in e._engine.snapshot().units:
        if unit.status.value != "EN_ROUTE" or unit.incident_id not in targets:
            continue
        cached = e._route_cache[(unit.unit_id, targets[unit.incident_id])]
        remaining = _remaining_edges(cached, unit.node_id)
        assert remaining is not None
        fresh = astar(e._graph, unit.node_id, targets[unit.incident_id], e._traffic)
        served_cost = sum(e._traffic.edge_time(edge) for edge in remaining)
        assert abs(served_cost - fresh.total_time_s) <= 1e-6 * max(1.0, fresh.total_time_s)
        checked += 1
    assert checked >= 1


# ---- nearest-k shortlist for smart dispatch (grid only, so it runs without the city map) ----

def _grid_parts():
    from app.adapters import alt, ryan_engine as RE
    RE.load_ryan(RYAN_REPO)
    from core.incident import Incident, IncidentType
    from core.strategies import SmartStrategy
    from sim.fleet import build_fleet, place_stations
    from sim.road_graph import Edge, RoadGraph
    from sim.routing import astar
    from sim.traffic import TrafficModel
    graph = RE._ryan_graph(RE.SyntheticRoadGraph(), Edge, RoadGraph)
    units, _ = build_fleet(place_stations(graph))
    traffic = TrafficModel(graph, RE._traffic_rng(1))
    router = alt.RouterWithFallback(graph, None, astar)
    nodes = sorted(graph.node_ids())
    incidents = []
    for i, node in enumerate(nodes[::7][:40], start=1):
        lat, lon = graph.position(node)
        kind = list(IncidentType)[i % len(IncidentType)]
        incidents.append(Incident(id=i, type=kind, severity=3, node_id=node, lat=lat, lon=lon, reported_at=0.0))
    return RE, SmartStrategy, graph, units, traffic, router, incidents


@needs_ryan
def test_nearest_k_with_a_large_k_is_ryans_smart_choice():
    RE, SmartStrategy, graph, units, traffic, router, incidents = _grid_parts()
    wrapped = RE.nearest_k_smart(SmartStrategy(), graph.position, 1000)
    for inc in incidents:
        assert (wrapped.choose_unit(inc, units, router, traffic).unit_id
                == SmartStrategy().choose_unit(inc, units, router, traffic).unit_id)


@needs_ryan
def test_nearest_k_only_offers_the_k_nearest_units_to_ryans_smart_strategy():
    from core.geo import haversine_m
    RE, SmartStrategy, graph, units, traffic, router, incidents = _grid_parts()
    wrapped = RE.nearest_k_smart(SmartStrategy(), graph.position, 1)
    for inc in incidents:
        suitable = [u for u in units if u.can_handle(inc.type)]
        nearest = min(suitable, key=lambda u: (haversine_m(*graph.position(u.current_node), inc.lat, inc.lon),
                                               u.unit_id))
        assert wrapped.choose_unit(inc, units, router, traffic).unit_id == nearest.unit_id


def test_fleet_setting_picks_the_stations_file(monkeypatch):
    from app.config import get_settings
    monkeypatch.delenv("FLEET", raising=False)
    assert get_settings().stations_csv.name == "stations.csv"
    monkeypatch.setenv("FLEET", "city")
    assert get_settings().stations_csv.name == "stations_city.csv"
    monkeypatch.setenv("FLEET", "everything")
    with pytest.raises(ValueError, match="FLEET"):
        get_settings()
