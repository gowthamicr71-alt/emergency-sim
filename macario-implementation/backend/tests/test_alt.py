# backend/tests/test_alt.py   (owner: Macario)
"""ALT routing against Ryan's astar(), on the synthetic grid (fast, no OSM download).

Needs RYAN_REPO (the folder with Ryan's sim/ and core/); skipped otherwise.
"""
import math
import os
import random

import pytest

RYAN_REPO = os.environ.get("RYAN_REPO", "").strip()
needs_ryan = pytest.mark.skipif(
    not RYAN_REPO or not os.path.exists(os.path.join(RYAN_REPO, "sim", "engine.py")),
    reason="set RYAN_REPO to the folder that contains Ryan's sim/ and core/",
)


@pytest.fixture(scope="module")
def world():
    from app.adapters import alt
    from app.adapters import ryan_engine as RE
    from app.fake_engine import SyntheticRoadGraph
    RE.load_ryan(RYAN_REPO)
    from sim.road_graph import Edge, RoadGraph
    from sim.routing import astar
    graph = RE._ryan_graph(SyntheticRoadGraph(), Edge, RoadGraph)
    index = alt.build_index(graph, n_landmarks=6, seed=3)
    return graph, index, astar


def _traffic(graph, seed, n_jams):
    from app.adapters import ryan_engine as RE
    from sim.traffic import TrafficModel
    model = TrafficModel(graph, RE._traffic_rng(seed))
    rng = random.Random(seed)
    edges = graph.edge_ids()
    for u, v, k in rng.sample(edges, min(n_jams, len(edges))):
        model.add_jam(u, v, k, rng.uniform(2.0, 5.0), 3600.0)
    return model


@needs_ryan
def test_alt_cost_equals_astar_free_flow(world):
    from app.adapters import alt
    graph, index, astar = world
    rng = random.Random(1)
    nodes = graph.node_ids()
    for _ in range(60):
        u, v = rng.choice(nodes), rng.choice(nodes)
        ref = astar(graph, u, v, None).total_time_s
        got = alt.alt_route(graph, index, u, v, None)
        assert math.isclose(got.total_time_s, ref, rel_tol=1e-9, abs_tol=1e-6)
        # The returned path is a real path from u to v over open roads.
        assert got.nodes[0] == u and got.nodes[-1] == v
        assert all(e.u == a and e.v == b for e, a, b in zip(got.edges, got.nodes, got.nodes[1:]))


@needs_ryan
def test_alt_cost_equals_astar_under_congestion(world):
    from app.adapters import alt
    graph, index, astar = world
    traffic = _traffic(graph, seed=5, n_jams=80)
    rng = random.Random(2)
    nodes = graph.node_ids()
    for _ in range(60):
        u, v = rng.choice(nodes), rng.choice(nodes)
        ref = astar(graph, u, v, traffic).total_time_s
        got = alt.alt_route(graph, index, u, v, traffic).total_time_s
        assert math.isclose(got, ref, rel_tol=1e-9, abs_tol=1e-6), (u, v, got, ref)


@needs_ryan
def test_same_node_gives_empty_route(world):
    from app.adapters import alt
    graph, index, _ = world
    node = graph.node_ids()[0]
    route = alt.alt_route(graph, index, node, node, None)
    assert route.total_time_s == 0.0 and route.edges == ()


@needs_ryan
def test_unknown_node_raises_like_astar(world):
    from app.adapters import alt
    from core.exceptions import RouteNotFoundError
    graph, index, _ = world
    with pytest.raises(RouteNotFoundError):
        alt.alt_route(graph, index, graph.node_ids()[0], -999, None)


@needs_ryan
def test_closed_road_is_avoided_and_unreachable_raises(world):
    from app.adapters import alt
    from core.exceptions import RouteNotFoundError
    graph, index, astar = world
    target = graph.node_ids()[-1]
    into = [e for u in graph.node_ids() for e in graph.neighbours(u) if e.v == target]
    for e in into:
        graph.close_edge(e.u, e.v, e.key)
    try:
        with pytest.raises(RouteNotFoundError):
            astar(graph, graph.node_ids()[0], target, None)
        with pytest.raises(RouteNotFoundError):
            alt.alt_route(graph, index, graph.node_ids()[0], target, None)
    finally:
        for e in into:
            graph.reopen_edge(e.u, e.v, e.key)


@needs_ryan
def test_router_falls_back_to_astar_when_alt_fails(world):
    from app.adapters import alt
    graph, index, astar = world

    class Broken:
        n_landmarks = 1

    router = alt.RouterWithFallback(graph, index, astar)
    router.index = Broken()          # forces an AttributeError inside ALT
    nodes = graph.node_ids()
    u, v = nodes[0], nodes[-1]
    got = router(u, v, None)
    assert math.isclose(got.total_time_s, astar(graph, u, v, None).total_time_s, rel_tol=1e-9)
    assert router.fallbacks == 1 and router.last_error


@needs_ryan
def test_router_without_index_uses_astar(world):
    from app.adapters import alt
    graph, _, astar = world
    router = alt.RouterWithFallback(graph, None, astar)
    nodes = graph.node_ids()
    got = router(nodes[0], nodes[-1], None)
    assert got.total_time_s == pytest.approx(astar(graph, nodes[0], nodes[-1], None).total_time_s)
    assert router.alt_calls == 0


@needs_ryan
def test_index_cache_round_trip(world, tmp_path):
    from app.adapters import alt
    graph, index, _ = world
    first = alt.build_index(graph, n_landmarks=6, seed=3, cache_dir=tmp_path)
    second = alt.build_index(graph, n_landmarks=6, seed=3, cache_dir=tmp_path)
    assert first.landmarks == second.landmarks == index.landmarks
    assert (second.to_lm == index.to_lm).all() and (second.from_lm == index.from_lm).all()


@needs_ryan
def test_index_refuses_a_graph_with_closed_roads(world):
    from app.adapters import alt
    graph, _, _ = world
    e = next(e for u in graph.node_ids() for e in graph.neighbours(u))
    graph.close_edge(e.u, e.v, e.key)
    try:
        with pytest.raises(alt.ALTError):
            alt.build_index(graph, n_landmarks=2)
    finally:
        graph.reopen_edge(e.u, e.v, e.key)
