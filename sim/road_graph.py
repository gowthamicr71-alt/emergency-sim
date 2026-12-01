"""The road network, stored as our own adjacency list.

Thread safety: nodes and edges are added while loading, before any other thread
starts, and never change afterwards. The only thing that changes later is the
set of closed roads; see ``RoadGraph.close_edge``.
"""

from __future__ import annotations

import math
import threading
from dataclasses import dataclass
from typing import Protocol

from core.vehicles import EdgeLike

EARTH_RADIUS_M = 6_371_000.0

# (start node, end node, key) identifies one edge.
EdgeId = tuple[int, int, int]


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the straight-line distance over the Earth's surface in metres."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    half_dphi = (phi2 - phi1) / 2
    half_dlambda = math.radians(lon2 - lon1) / 2
    a = math.sin(half_dphi) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(half_dlambda) ** 2
    # min() protects asin from a value such as 1.0000000000000002.
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


@dataclass(frozen=True)
class Edge:
    """A one-way road from node ``u`` to node ``v``; it can never be changed."""

    u: int
    v: int
    key: int  # tells apart parallel roads between the same two nodes
    length_m: float
    base_time_s: float  # travel time with no traffic
    u_lat: float
    u_lon: float
    v_lat: float
    v_lon: float


class TrafficLike(Protocol):
    """Anything that knows how congested a road is (TrafficModel, M3)."""

    def congestion_factor(self, edge: EdgeLike) -> float:
        """Return 1.0 for free flow, more for slower traffic."""


class RoadGraph:
    """A directed road network.

    The adjacency list maps each node to the list of roads leaving it. It needs
    memory for V nodes + E edges only, and listing the roads out of one node is
    immediate, which is exactly what Dijkstra and A* do all the time.
    """

    def __init__(self) -> None:
        """Create an empty network."""
        self._positions: dict[int, tuple[float, float]] = {}  # node -> (lat, lon)
        self._adjacency: dict[int, list[Edge]] = {}
        self._edge_ids: set[EdgeId] = set()
        self._closed: frozenset[EdgeId] = frozenset()
        self._closed_lock = threading.Lock()
        self._max_speed_m_per_s = 0.0

    @property
    def max_speed_m_per_s(self) -> float:
        """The highest speed possible on any road (0.0 if there are no roads)."""
        return self._max_speed_m_per_s

    def add_node(self, node_id: int, lat: float, lon: float) -> None:
        """Add a junction."""
        if node_id in self._positions:
            raise ValueError(f"node {node_id} was already added")
        self._positions[node_id] = (lat, lon)
        self._adjacency[node_id] = []

    def add_edge(self, edge: Edge) -> None:
        """Add a one-way road between two nodes that were added before."""
        edge_id = (edge.u, edge.v, edge.key)
        if edge.u not in self._positions or edge.v not in self._positions:
            raise ValueError(f"edge {edge_id} uses an unknown node")
        if edge_id in self._edge_ids:
            raise ValueError(f"edge {edge_id} was already added")
        if not (math.isfinite(edge.base_time_s) and edge.base_time_s > 0):
            raise ValueError(f"edge {edge_id} needs a travel time above zero")
        if not (math.isfinite(edge.length_m) and edge.length_m >= 0):
            raise ValueError(f"edge {edge_id} needs a length of zero or more")
        self._adjacency[edge.u].append(edge)
        self._edge_ids.add(edge_id)
        # A road cannot really be shorter than the straight line. Taking the
        # larger value keeps the A* heuristic safe if map lengths are rounded.
        distance = max(edge.length_m, self.straight_line_m(edge.u, edge.v))
        self._max_speed_m_per_s = max(self._max_speed_m_per_s, distance / edge.base_time_s)

    def has_node(self, node_id: int) -> bool:
        """Return True if the junction exists."""
        return node_id in self._positions

    def has_edge(self, u: int, v: int, key: int = 0) -> bool:
        """Return True if the road exists (open or closed)."""
        return (u, v, key) in self._edge_ids

    def node_ids(self) -> list[int]:
        """Return all junctions in the order they were added."""
        return list(self._positions)

    def edge_ids(self) -> list[EdgeId]:
        """Return all roads (open and closed), grouped by start node.

        A fixed order matters: the traffic model picks random roads from this
        list, and the same seed must always pick the same roads.
        """
        return [(e.u, e.v, e.key) for edges in self._adjacency.values() for e in edges]

    def position(self, node_id: int) -> tuple[float, float]:
        """Return (lat, lon) of a junction."""
        if node_id not in self._positions:
            raise ValueError(f"unknown node {node_id}")
        return self._positions[node_id]

    def straight_line_m(self, node_a: int, node_b: int) -> float:
        """Return the straight-line distance between two nodes in metres."""
        return haversine_m(*self._positions[node_a], *self._positions[node_b])

    def nearest_node(self, lat: float, lon: float) -> int:
        """Return the junction closest to a point.

        This checks every node, O(V). That is fast enough for a few thousand
        nodes and is easy to understand.
        """
        if not self._positions:
            raise ValueError("the road graph is empty")
        return min(
            self._positions,
            key=lambda node_id: haversine_m(lat, lon, *self._positions[node_id]),
        )

    def neighbours(self, node_id: int) -> list[Edge]:
        """Return the open roads leaving a node, as a new list."""
        if node_id not in self._adjacency:
            raise ValueError(f"unknown node {node_id}")
        closed = self._closed
        return [e for e in self._adjacency[node_id] if (e.u, e.v, e.key) not in closed]

    def edge_time(self, edge: EdgeLike, traffic: TrafficLike | None = None) -> float:
        """Return the travel time in seconds now; infinity if the road is closed."""
        if (edge.u, edge.v, edge.key) in self._closed:
            return math.inf
        if traffic is None:
            return edge.base_time_s
        factor = traffic.congestion_factor(edge)
        # Written as "not >=" so that NaN is rejected too.
        if not factor >= 1.0:
            raise ValueError(f"congestion factor must be 1 or more, got {factor}")
        return edge.base_time_s * factor

    def close_edge(self, u: int, v: int, key: int = 0) -> None:
        """Close a road. Closing a closed road changes nothing.

        Thread safety (snapshot swap): the frozenset is never modified. A writer
        builds a new one and swaps it in with one assignment, so readers always
        see a complete old or new set and need no lock. Writers do take a lock;
        otherwise two of them could start from the same old set and one of the
        two changes would be lost.
        """
        edge_id = self._existing_id(u, v, key)
        with self._closed_lock:
            self._closed = self._closed | {edge_id}

    def reopen_edge(self, u: int, v: int, key: int = 0) -> None:
        """Reopen a road. Reopening an open road changes nothing."""
        edge_id = self._existing_id(u, v, key)
        with self._closed_lock:
            self._closed = self._closed - {edge_id}

    def _existing_id(self, u: int, v: int, key: int) -> EdgeId:
        """Return the edge id, or raise an error if there is no such road."""
        if not self.has_edge(u, v, key):
            raise ValueError(f"no edge {(u, v, key)}")
        return (u, v, key)
