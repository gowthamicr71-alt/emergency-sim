"""Small synthetic road networks for tests (never downloaded).

A network is plain data (a list of nodes and a list of roads), so a test can
build our RoadGraph and an independent networkx graph from the same data.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from core.geo import haversine_m
from sim.road_graph import Edge, RoadGraph


@dataclass
class Network:
    """Raw road data: node id -> (lat, lon), and a list of edges."""

    nodes: dict[int, tuple[float, float]] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)

    def add_road(
        self,
        u: int,
        v: int,
        base_time_s: float,
        length_m: float | None = None,
        key: int = 0,
    ) -> None:
        """Add a one-way road; its length defaults to the straight-line distance."""
        u_lat, u_lon = self.nodes[u]
        v_lat, v_lon = self.nodes[v]
        if length_m is None:
            length_m = haversine_m(u_lat, u_lon, v_lat, v_lon)
        self.edges.append(Edge(u, v, key, length_m, base_time_s, u_lat, u_lon, v_lat, v_lon))

    def to_road_graph(self) -> RoadGraph:
        """Build our own graph from the data."""
        graph = RoadGraph()
        for node_id, (lat, lon) in self.nodes.items():
            graph.add_node(node_id, lat, lon)
        for edge in self.edges:
            graph.add_edge(edge)
        return graph


def diamond() -> Network:
    """Two ways from 1 to 4: via 2 (30 s + 30 s) or via 3 (20 s + 50 s).

    Node 5 is not connected to anything.
    """
    network = Network(
        nodes={
            1: (12.900, 77.480),
            2: (12.901, 77.481),
            3: (12.899, 77.481),
            4: (12.900, 77.482),
            5: (12.950, 77.550),
        }
    )
    network.add_road(1, 2, 30.0)
    network.add_road(2, 4, 30.0)
    network.add_road(1, 3, 20.0)
    network.add_road(3, 4, 50.0)
    return network


def random_city(size: int = 12, seed: int = 7) -> Network:
    """A ``size`` x ``size`` street grid with uneven blocks and speeds.

    Some streets are one-way and some have a second, parallel road.
    """
    rng = random.Random(seed)  # noqa: S311 - test data, not security
    network = Network()
    for row in range(size):
        for col in range(size):
            lat = 12.90 + row * 0.002 + rng.uniform(-0.0006, 0.0006)
            lon = 77.48 + col * 0.002 + rng.uniform(-0.0006, 0.0006)
            network.nodes[row * size + col] = (lat, lon)

    def add_street(u: int, v: int, key: int = 0) -> None:
        straight = haversine_m(*network.nodes[u], *network.nodes[v])
        length = straight * rng.uniform(1.0, 1.4)  # roads are never shorter than straight
        speed_m_per_s = rng.uniform(20.0, 60.0) / 3.6
        network.add_road(u, v, length / speed_m_per_s, length, key)

    for row in range(size):
        for col in range(size):
            here = row * size + col
            neighbours = []
            if col + 1 < size:
                neighbours.append(here + 1)
            if row + 1 < size:
                neighbours.append(here + size)
            for other in neighbours:
                add_street(here, other)
                if rng.random() > 0.15:  # 15% of streets are one-way
                    add_street(other, here)
                if rng.random() < 0.10:  # 10% have a parallel road
                    add_street(here, other, key=1)
    return network
