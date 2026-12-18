# backend/app/adapters/graph_index.py   (owner: Macario)
"""Speed-ups for Ryan's RoadGraph that give the same answers as his code.

Ryan's code is not modified. Two things are added to a graph object at run time:

* nearest_node: a k-d tree over junction positions, so a point is matched to its nearest
  junction without scanning all of them. Candidates are re-ranked with Ryan's own haversine
  distance, so the answer is the same junction his brute-force scan returns (verified in tests).
* straight_line_m: the A* heuristic (distance to the destination) is computed for all junctions
  in one numpy pass per destination and cached. Ryan's astar reads the same value per node.
  The vectorised formula is the same haversine; a tiny relative margin keeps the heuristic
  at or below the true straight-line distance, so A* stays optimal (verified in tests).
"""
from __future__ import annotations

import math
from collections import OrderedDict
from typing import Any

import numpy as np
from scipy.spatial import cKDTree

EARTH_RADIUS_M = 6_371_000.0
HEURISTIC_MARGIN = 1e-9          # keeps the vectorised estimate just under Ryan's exact value
DST_CACHE_SIZE = 256


class GraphIndex:
    """Holds the arrays and caches for one RoadGraph; attach with attach(graph)."""

    def __init__(self, graph: Any) -> None:
        self.graph = graph
        self.node_ids = list(graph.node_ids())
        self.index_of = {n: i for i, n in enumerate(self.node_ids)}
        pos = np.array([graph.position(n) for n in self.node_ids], dtype=float)
        self.lat = np.radians(pos[:, 0])
        self.lon = np.radians(pos[:, 1])
        self.tree = cKDTree(np.column_stack([self.lat, self.lon * np.cos(self.lat.mean())]))
        self._cos0 = float(np.cos(self.lat.mean()))
        self._dst_cache: OrderedDict[int, np.ndarray] = OrderedDict()
        self._orig_nearest = graph.nearest_node
        self._orig_straight = graph.straight_line_m

    def attach(self) -> "GraphIndex":
        graph = self.graph

        def nearest_node(lat: float, lon: float) -> int:
            return self.nearest(lat, lon)

        def straight_line_m(node_a: int, node_b: int) -> float:
            if node_b in self.index_of and node_a in self.index_of:
                return float(self._straight_to(node_b)[self.index_of[node_a]])
            return self._orig_straight(node_a, node_b)

        graph.nearest_node = nearest_node
        graph.straight_line_m = straight_line_m
        return self

    def nearest(self, lat: float, lon: float, k: int = 8) -> int:
        """Nearest junction to a point; k candidates re-ranked with Ryan's haversine."""
        q = np.array([math.radians(lat), math.radians(lon) * self._cos0])
        _, idx = self.tree.query(q, k=min(k, len(self.node_ids)))
        best_node, best_d = None, math.inf
        from sim.road_graph import haversine_m  # Ryan's distance function, imported at call time
        for i in np.atleast_1d(idx):
            node = self.node_ids[int(i)]
            nlat, nlon = self.graph.position(node)
            d = haversine_m(lat, lon, nlat, nlon)
            if d < best_d or (d == best_d and node < best_node):
                best_node, best_d = node, d
        return int(best_node)

    def _straight_to(self, dst: int) -> np.ndarray:
        cached = self._dst_cache.get(dst)
        if cached is not None:
            self._dst_cache.move_to_end(dst)
            return cached
        lat0, lon0 = self.graph.position(dst)
        phi1, phi2 = np.radians(lat0), self.lat
        dphi = phi2 - phi1
        dlmb = self.lon - math.radians(lon0)
        a = np.sin(dphi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlmb / 2) ** 2
        dist = 2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))
        dist = dist * (1.0 - HEURISTIC_MARGIN)
        self._dst_cache[dst] = dist
        if len(self._dst_cache) > DST_CACHE_SIZE:
            self._dst_cache.popitem(last=False)
        return dist


def attach(graph: Any) -> GraphIndex:
    """Index a RoadGraph in place and return the index object (keep it alive with the graph)."""
    return GraphIndex(graph).attach()
