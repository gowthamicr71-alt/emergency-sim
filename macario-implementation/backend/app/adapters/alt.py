# backend/app/adapters/alt.py   (owner: Macario)
"""ALT (A* with landmarks) routing on Ryan's road graph, as a separate adapter.

Ryan's sim/routing.py is not edited. This module runs the same search loop as his _search(),
but its heuristic comes from landmark distances instead of straight-line distance.

Why the heuristic is admissible and consistent
----------------------------------------------
Let base(u, v) be Ryan's free-flow travel time of a road (edge.base_time_s). Every real travel
time is base(u, v) * factor with factor >= 1, or infinity for a closed road, so the real cost is
never below base(u, v). The landmark distances below are shortest paths on base times over the
whole graph (all roads, including any closed later). For a landmark L and any nodes v, t:

    d(v, t) >= d(v, L) - d(t, L)          (triangle inequality)
    d(v, t) >= d(L, t) - d(L, v)

so h(v) = max over landmarks of those two bounds is a lower bound on the real cost from v to t.
The bound is also consistent, because each term telescopes along an edge, so h(u) - h(v) <=
base(u, v) <= real cost of the edge. A* with a consistent heuristic returns an optimal route, so
the cost matches Ryan's astar() up to floating-point rounding. Equally optimal paths may differ.

Landmark data is built once per graph and cached on disk. It must be built before any road is
closed, because the distances must come from the full graph; build_index() checks this.
"""
from __future__ import annotations

import hashlib
import heapq
import math
from pathlib import Path
from typing import Any

import numpy as np

DEFAULT_LANDMARKS = 12
DEFAULT_SEED = 0


class ALTError(RuntimeError):
    """The landmark index cannot be built or used for this graph."""


class ALTIndex:
    """Landmark distances for one road graph.

    to_lm[i, k]   = d(node i, landmark k) on base times (backward search from the landmark)
    from_lm[i, k] = d(landmark k, node i) on base times (forward search from the landmark)
    """

    def __init__(self, node_ids: list[int], landmarks: list[int], to_lm: np.ndarray,
                 from_lm: np.ndarray, fingerprint: str) -> None:
        self.node_ids = node_ids
        self.index_of = {n: i for i, n in enumerate(node_ids)}
        self.landmarks = landmarks
        self.to_lm = to_lm
        self.from_lm = from_lm
        self.fingerprint = fingerprint

    @property
    def n_landmarks(self) -> int:
        return len(self.landmarks)

    def memory_mb(self) -> float:
        return (self.to_lm.nbytes + self.from_lm.nbytes) / 1e6


def _base_edges(graph: Any) -> tuple[list[int], list[tuple[int, int, float]]]:
    """Every road with its free-flow time. Raises if any road is closed (the index needs all roads)."""
    ids = graph.node_ids()
    edges: list[tuple[int, int, float]] = []
    for u in ids:
        for e in graph.neighbours(u):
            edges.append((e.u, e.v, e.base_time_s))
    if len(edges) != len(graph.edge_ids()):
        raise ALTError("build the ALT index before any road is closed (it needs the full graph)")
    return ids, edges


def fingerprint(node_ids: list[int], edges: list[tuple[int, int, float]], n_landmarks: int,
                seed: int) -> str:
    h = hashlib.sha256()
    h.update(f"{len(node_ids)}|{len(edges)}|{n_landmarks}|{seed}".encode())
    arr = np.asarray(edges, dtype=np.float64)
    h.update(arr.tobytes())
    h.update(np.asarray(node_ids, dtype=np.int64).tobytes())
    return h.hexdigest()[:16]


def build_index(graph: Any, n_landmarks: int = DEFAULT_LANDMARKS, seed: int = DEFAULT_SEED,
                cache_dir: str | Path | None = None) -> ALTIndex:
    """Landmark distances for ``graph``; loaded from ``cache_dir`` when the same graph was seen before."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import dijkstra

    if n_landmarks < 1:
        raise ALTError("n_landmarks must be at least 1")
    node_ids, edges = _base_edges(graph)
    if not node_ids:
        raise ALTError("the road graph is empty")
    fp = fingerprint(node_ids, edges, n_landmarks, seed)
    path = Path(cache_dir) / f"alt_{fp}.npz" if cache_dir else None
    if path is not None and path.exists():
        with np.load(path) as data:
            return ALTIndex(node_ids, [int(x) for x in data["landmarks"]],
                            data["to_lm"], data["from_lm"], fp)

    index_of = {n: i for i, n in enumerate(node_ids)}
    best: dict[tuple[int, int], float] = {}
    for u, v, t in edges:
        key = (index_of[u], index_of[v])
        if t < best.get(key, math.inf):
            best[key] = t  # parallel roads: keep the fastest, as the search would
    rows = np.fromiter((k[0] for k in best), dtype=np.int64, count=len(best))
    cols = np.fromiter((k[1] for k in best), dtype=np.int64, count=len(best))
    vals = np.fromiter(best.values(), dtype=np.float64, count=len(best))
    n = len(node_ids)
    matrix = csr_matrix((vals, (rows, cols)), shape=(n, n))

    # Farthest-point selection: each new landmark is the node furthest from the chosen ones.
    rng = np.random.default_rng(seed)
    first = int(rng.integers(n))
    chosen = [first]
    from_rows = [dijkstra(matrix, directed=True, indices=[first])[0]]
    nearest = from_rows[0].copy()
    for _ in range(1, min(n_landmarks, n)):
        candidates = np.where(np.isfinite(nearest), nearest, -1.0)
        nxt = int(np.argmax(candidates))
        chosen.append(nxt)
        row = dijkstra(matrix, directed=True, indices=[nxt])[0]
        from_rows.append(row)
        nearest = np.minimum(nearest, row)
    from_lm = np.vstack(from_rows)                                   # (L, n): d(landmark, v)
    to_lm = dijkstra(matrix.T.tocsr(), directed=True, indices=chosen)  # (L, n): d(v, landmark)
    index = ALTIndex(node_ids, chosen, np.ascontiguousarray(to_lm.T), np.ascontiguousarray(from_lm.T), fp)
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, landmarks=np.asarray(chosen, dtype=np.int64), to_lm=index.to_lm,
                 from_lm=index.from_lm)
    return index


def _heuristic_terms(index: ALTIndex, target: int) -> tuple[np.ndarray, np.ndarray]:
    ti = index.index_of[target]
    return index.to_lm[ti], index.from_lm[ti]


def _h(index: ALTIndex, vi: int, to_t: np.ndarray, from_t: np.ndarray) -> float:
    """Landmark lower bound on the free-flow time from node index ``vi`` to the target."""
    a = index.to_lm[vi] - to_t          # d(v, L) - d(t, L)
    b = from_t - index.from_lm[vi]      # d(L, t) - d(L, v)
    # inf - inf carries no information about the bound; treat it as no bound.
    a = np.where(np.isnan(a), -np.inf, a)
    b = np.where(np.isnan(b), -np.inf, b)
    best = max(float(a.max()), float(b.max()), 0.0)
    return best


def alt_route(graph: Any, index: ALTIndex, src: int, dst: int, traffic: Any = None):
    """Fastest route from ``src`` to ``dst`` with Ryan's cost model and the ALT heuristic.

    Returns Ryan's sim.routing.Route. Raises Ryan's RouteNotFoundError exactly where astar() does.
    """
    from core.exceptions import RouteNotFoundError
    from sim.routing import Route

    if not graph.has_node(src) or not graph.has_node(dst):
        raise RouteNotFoundError(f"node {src} or {dst} is not on the map")
    to_t, from_t = _heuristic_terms(index, dst)
    best_time: dict[int, float] = {src: 0.0}
    arrived_by: dict[int, Any] = {}
    settled: set[int] = set()
    heap: list[tuple[float, int]] = [(_h(index, index.index_of[src], to_t, from_t), src)]
    while heap:
        _, node = heapq.heappop(heap)
        if node in settled:
            continue
        settled.add(node)
        if node == dst:
            edges: list[Any] = []
            cur = dst
            while cur != src:
                edge = arrived_by[cur]
                edges.append(edge)
                cur = edge.u
            edges.reverse()
            nodes = (src, *(e.v for e in edges))
            return Route(nodes, tuple(edges), best_time[dst], len(settled))
        for edge in graph.neighbours(node):
            new_time = best_time[node] + graph.edge_time(edge, traffic)
            if new_time < best_time.get(edge.v, math.inf):
                best_time[edge.v] = new_time
                arrived_by[edge.v] = edge
                h = _h(index, index.index_of[edge.v], to_t, from_t)
                heapq.heappush(heap, (new_time + h, edge.v))
    raise RouteNotFoundError(f"no open road from node {src} to node {dst}")


class RouterWithFallback:
    """Ryan's router signature (src, dst, traffic) that uses ALT and falls back to Ryan's astar().

    Any error from ALT other than "no route" makes that single call use astar() and is counted.
    ``alt_calls``, ``fallbacks`` and ``last_error`` let tests and the dashboard see what happened.
    """

    def __init__(self, graph: Any, index: ALTIndex | None, astar_fn: Any) -> None:
        self.graph = graph
        self.index = index
        self.astar_fn = astar_fn
        self.alt_calls = 0
        self.fallbacks = 0
        self.last_error: str | None = None

    def __call__(self, src: int, dst: int, traffic: Any = None):
        from core.exceptions import RouteNotFoundError
        if self.index is None:
            return self.astar_fn(self.graph, src, dst, traffic)
        try:
            self.alt_calls += 1
            return alt_route(self.graph, self.index, src, dst, traffic)
        except RouteNotFoundError:
            raise
        except Exception as exc:  # noqa: BLE001 - any ALT failure must fall back, not break dispatch
            self.fallbacks += 1
            self.last_error = f"{type(exc).__name__}: {exc}"
            return self.astar_fn(self.graph, src, dst, traffic)
