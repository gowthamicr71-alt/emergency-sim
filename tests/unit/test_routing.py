"""Tests for sim/routing.py, including a comparison with networkx."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import replace

import networkx as nx
import pytest

from core.exceptions import RouteNotFoundError
from core.vehicles import EdgeLike
from sim.road_graph import RoadGraph
from sim.routing import Route, astar, dijkstra, minimum_travel_time
from tests.fixtures.graphs import Network, diamond, random_city

Search = Callable[..., Route]
both_searches = pytest.mark.parametrize("search", [dijkstra, astar])


class TableTraffic:
    """Congestion factors looked up per edge; 1.0 if an edge is not listed."""

    def __init__(self, factors: dict[tuple[int, int, int], float]) -> None:
        self.factors = factors

    def congestion_factor(self, edge: EdgeLike) -> float:
        return self.factors.get((edge.u, edge.v, edge.key), 1.0)


# ------------------------------------------------------------ hand-checked routes


@both_searches
def test_fastest_route(search: Search) -> None:
    route = search(diamond().to_road_graph(), 1, 4)
    assert route.nodes == (1, 2, 4)
    assert [(e.u, e.v) for e in route.edges] == [(1, 2), (2, 4)]
    assert route.total_time_s == 60.0


@both_searches
def test_traffic_changes_the_route(search: Search) -> None:
    traffic = TableTraffic({(2, 4, 0): 2.0})  # via 2 now takes 30 + 60 = 90 s
    route = search(diamond().to_road_graph(), 1, 4, traffic)
    assert route.nodes == (1, 3, 4)
    assert route.total_time_s == 70.0


@both_searches
def test_closed_road_is_avoided(search: Search) -> None:
    graph = diamond().to_road_graph()
    graph.close_edge(1, 2)
    assert search(graph, 1, 4).nodes == (1, 3, 4)


@both_searches
def test_infinitely_slow_road_is_avoided(search: Search) -> None:
    traffic = TableTraffic({(1, 2, 0): float("inf"), (1, 3, 0): float("inf")})
    with pytest.raises(RouteNotFoundError):
        search(diamond().to_road_graph(), 1, 4, traffic)


@both_searches
def test_faster_parallel_road_is_chosen(search: Search) -> None:
    network = diamond()
    network.edges.append(replace(network.edges[0], key=1, base_time_s=12.0))
    route = search(network.to_road_graph(), 1, 4)
    assert route.edges[0].key == 1
    assert route.total_time_s == 42.0


@both_searches
def test_route_to_the_same_node_is_empty(search: Search) -> None:
    route = search(diamond().to_road_graph(), 1, 1)
    assert (route.nodes, route.edges, route.total_time_s) == ((1,), (), 0.0)


@both_searches
@pytest.mark.parametrize(
    ("src", "dst"),
    [(1, 5), (4, 1), (99, 1), (1, 99), (99, 99)],
    ids=["island", "one-way", "unknown start", "unknown end", "unknown both"],
)
def test_unreachable_target_raises(search: Search, src: int, dst: int) -> None:
    with pytest.raises(RouteNotFoundError):
        search(diamond().to_road_graph(), src, dst)


# ------------------------------------------------------------ against networkx


def to_networkx(network: Network, factors: dict[tuple[int, int, int], float]) -> nx.MultiDiGraph:
    """Build an independent networkx graph from the same raw data."""
    result = nx.MultiDiGraph()
    result.add_nodes_from(network.nodes)
    for e in network.edges:
        factor = factors.get((e.u, e.v, e.key), 1.0)
        result.add_edge(e.u, e.v, key=e.key, weight=e.base_time_s * factor)
    return result


def reachable_pairs(reference: nx.MultiDiGraph, count: int, seed: int) -> list[tuple[int, int]]:
    """Pick ``count`` random pairs of different nodes that have a path."""
    rng = random.Random(seed)  # noqa: S311 - test data, not security
    nodes = sorted(reference.nodes)
    pairs: list[tuple[int, int]] = []
    while len(pairs) < count:
        src, dst = rng.sample(nodes, 2)
        if nx.has_path(reference, src, dst):
            pairs.append((src, dst))
    return pairs


def random_factors(network: Network) -> dict[tuple[int, int, int], float]:
    """Give about half of all roads a congestion factor from 1 to 5."""
    rng = random.Random(3)  # noqa: S311 - test data, not security
    return {(e.u, e.v, e.key): rng.uniform(1.0, 5.0) for e in network.edges if rng.random() < 0.5}


@both_searches
@pytest.mark.parametrize("with_traffic", [False, True])
def test_cost_matches_networkx_on_50_random_pairs(search: Search, with_traffic: bool) -> None:
    network = random_city()
    factors = random_factors(network) if with_traffic else {}
    reference = to_networkx(network, factors)
    graph = network.to_road_graph()
    traffic = TableTraffic(factors)
    for src, dst in reachable_pairs(reference, count=50, seed=1):
        expected = nx.shortest_path_length(reference, src, dst, weight="weight")
        route = search(graph, src, dst, traffic)
        assert route.total_time_s == pytest.approx(expected, abs=1e-6)
        # The returned path must really exist and really cost that much.
        assert (route.nodes[0], route.nodes[-1]) == (src, dst)
        assert [(e.u, e.v) for e in route.edges] == list(
            zip(route.nodes, route.nodes[1:], strict=False)
        )
        cost = sum(reference[e.u][e.v][e.key]["weight"] for e in route.edges)
        assert cost == pytest.approx(expected, abs=1e-6)


def test_astar_never_expands_more_nodes_than_dijkstra() -> None:
    network = random_city()
    graph = network.to_road_graph()
    total_dijkstra = total_astar = 0
    for src, dst in reachable_pairs(to_networkx(network, {}), count=50, seed=1):
        by_dijkstra = dijkstra(graph, src, dst).nodes_expanded
        by_astar = astar(graph, src, dst).nodes_expanded
        assert by_astar <= by_dijkstra
        total_dijkstra += by_dijkstra
        total_astar += by_astar
    # The heuristic must make a real difference, not just tie.
    assert total_astar < 0.8 * total_dijkstra


def test_expansion_counts_by_hand() -> None:
    # Dijkstra settles 1 (0 s), 3 (20 s), 2 (30 s) and then 4 (60 s).
    assert dijkstra(diamond().to_road_graph(), 1, 4).nodes_expanded == 4
    assert dijkstra(diamond().to_road_graph(), 1, 1).nodes_expanded == 1


def test_heuristic_never_overestimates() -> None:
    network = random_city(size=8)
    graph = network.to_road_graph()
    reference = to_networkx(network, {})
    for dst in (0, 27, 63):
        true_times = nx.shortest_path_length(reference, target=dst, weight="weight")
        for node, true_time in true_times.items():
            assert minimum_travel_time(graph, node, dst) <= true_time + 1e-9


def test_heuristic_is_zero_when_the_graph_has_no_roads() -> None:
    graph = RoadGraph()
    graph.add_node(1, 12.90, 77.48)
    graph.add_node(2, 12.91, 77.48)
    assert minimum_travel_time(graph, 1, 2) == 0.0
    with pytest.raises(RouteNotFoundError):
        astar(graph, 1, 2)
