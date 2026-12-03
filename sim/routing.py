"""Fastest-route search: our own Dijkstra and A*, using a min-heap.

Thread safety: every search keeps its data in local variables, so many threads
can search the same graph at once. Traffic may change during a search, so the
result is the best route for the travel times seen while searching.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable
from dataclasses import dataclass

from core.exceptions import RouteNotFoundError
from sim.road_graph import Edge, RoadGraph, TrafficLike


@dataclass(frozen=True)
class Route:
    """A path through the road network.

    ``nodes_expanded`` counts how many nodes the search settled, which lets us
    compare the work done by Dijkstra and A*.
    """

    nodes: tuple[int, ...]
    edges: tuple[Edge, ...]
    total_time_s: float
    nodes_expanded: int


def dijkstra(graph: RoadGraph, src: int, dst: int, traffic: TrafficLike | None = None) -> Route:
    """Return the fastest route by exploring outwards from ``src``.

    Time complexity: O((V + E) log E) with a binary heap.
    """
    return _search(graph, src, dst, traffic, estimate=lambda node: 0.0)


def astar(graph: RoadGraph, src: int, dst: int, traffic: TrafficLike | None = None) -> Route:
    """Return the fastest route, exploring nodes that lie towards ``dst`` first.

    The heuristic is ``minimum_travel_time``. A* finds an optimal route because:

    * It is admissible (never too high). No road is shorter than the straight
      line, no road is faster than the top speed, and congestion (factor >= 1)
      only makes roads slower. So the real time can never be below it.
    * It is consistent. Driving one edge can reduce the straight-line time left
      by at most the time that edge takes, so a settled node is never improved.
    """
    return _search(
        graph, src, dst, traffic, estimate=lambda node: minimum_travel_time(graph, node, dst)
    )


def minimum_travel_time(graph: RoadGraph, node: int, dst: int) -> float:
    """Return the time of a straight drive to ``dst`` at the network's top speed."""
    if graph.max_speed_m_per_s == 0.0:  # no roads at all
        return 0.0
    return graph.straight_line_m(node, dst) / graph.max_speed_m_per_s


def _search(
    graph: RoadGraph,
    src: int,
    dst: int,
    traffic: TrafficLike | None,
    estimate: Callable[[int], float],
) -> Route:
    """Run the search shared by Dijkstra and A*; only ``estimate`` differs.

    Each heap entry is (time from src + estimated time left, node). The heap
    always gives us the entry with the smallest total next.
    """
    if not graph.has_node(src) or not graph.has_node(dst):
        raise RouteNotFoundError(f"node {src} or {dst} is not on the map")

    best_time: dict[int, float] = {src: 0.0}
    arrived_by: dict[int, Edge] = {}  # the edge used to reach each node
    settled: set[int] = set()
    heap: list[tuple[float, int]] = [(estimate(src), src)]

    while heap:
        _, node = heapq.heappop(heap)
        if node in settled:
            continue  # an old, slower entry: a better one was handled already
        settled.add(node)
        if node == dst:
            return _build_route(src, dst, best_time[dst], arrived_by, len(settled))
        for edge in graph.neighbours(node):
            new_time = best_time[node] + graph.edge_time(edge, traffic)
            # A closed road has infinite time, so it never passes this check.
            if new_time < best_time.get(edge.v, math.inf):
                best_time[edge.v] = new_time
                arrived_by[edge.v] = edge
                heapq.heappush(heap, (new_time + estimate(edge.v), edge.v))

    raise RouteNotFoundError(f"no open road from node {src} to node {dst}")


def _build_route(
    src: int, dst: int, total_time_s: float, arrived_by: dict[int, Edge], nodes_expanded: int
) -> Route:
    """Follow the stored edges back from ``dst`` to ``src`` and reverse them."""
    edges: list[Edge] = []
    node = dst
    while node != src:
        edge = arrived_by[node]
        edges.append(edge)
        node = edge.u
    edges.reverse()
    nodes = (src, *(edge.v for edge in edges))
    return Route(nodes, tuple(edges), total_time_s, nodes_expanded)
