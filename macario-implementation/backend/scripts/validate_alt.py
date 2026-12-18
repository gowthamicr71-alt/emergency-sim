# backend/scripts/validate_alt.py   (owner: Macario)
"""Check that ALT returns Ryan's optimal cost, and measure both searches on the city graph.

    ENGINE=ryan RYAN_REPO=<folder with Ryan's sim/ and core/> python scripts/validate_alt.py [--pairs 60]

Pairs cover nearby, cross-city and long routes, under free-flow and congested traffic, plus an
unreachable destination and a source equal to the destination. Output: docs/benchmarks/alt_validation.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.adapters import alt, graph_index  # noqa: E402
from app.adapters import ryan_engine as RE  # noqa: E402

OUT = BACKEND.parent / "docs" / "benchmarks" / "alt_validation.json"
ALT_CACHE = BACKEND.parent.parent / "maps-cache" / "alt"
TOL_REL = 1e-9
TOL_ABS = 1e-6


def pct(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    s = sorted(values)
    return s[min(len(s) - 1, int(math.ceil(q * len(s))) - 1)]


def stats(values: list[float]) -> dict:
    if not values:
        return {}
    return {"n": len(values), "mean": sum(values) / len(values), "median": pct(values, 0.5),
            "p95": pct(values, 0.95), "max": max(values)}


def pick_pairs(graph, rng: random.Random, n: int) -> list[tuple[str, int, int]]:
    ids = graph.node_ids()
    pairs: list[tuple[str, int, int]] = []
    # Nearby: a node and a junction a few hops away (about 1 to 3 km).
    for _ in range(n // 3):
        u = rng.choice(ids)
        frontier = [u]
        seen = {u}
        for _ in range(rng.randint(15, 60)):
            nxt = []
            for x in frontier:
                for e in graph.neighbours(x):
                    if e.v not in seen:
                        seen.add(e.v)
                        nxt.append(e.v)
            if not nxt:
                break
            frontier = nxt
        pairs.append(("nearby", u, rng.choice(frontier)))
    # Long and cross-city: random junctions, the first half forced to be far apart.
    while len([p for p in pairs if p[0] != "nearby"]) < n - 2:
        u, v = rng.choice(ids), rng.choice(ids)
        d = graph.straight_line_m(u, v)
        kind = "long" if d > 8000 else "cross_city" if d > 3000 else "short"
        pairs.append((kind, u, v))
    pairs.append(("same_node", ids[0], ids[0]))
    return pairs


def run_pairs(graph, index, pairs, traffic, label: str, astar_fn) -> dict:
    from core.exceptions import RouteNotFoundError
    rows = []
    mismatches = []
    for kind, u, v in pairs:
        t0 = time.perf_counter()
        try:
            ref = astar_fn(graph, u, v, traffic)
            ref_cost, ref_ms, ref_exp = ref.total_time_s, (time.perf_counter() - t0) * 1000, ref.nodes_expanded
        except RouteNotFoundError:
            ref_cost, ref_ms, ref_exp = None, (time.perf_counter() - t0) * 1000, 0
        t1 = time.perf_counter()
        try:
            got = alt.alt_route(graph, index, u, v, traffic)
            got_cost, got_ms, got_exp = got.total_time_s, (time.perf_counter() - t1) * 1000, got.nodes_expanded
        except RouteNotFoundError:
            got_cost, got_ms, got_exp = None, (time.perf_counter() - t1) * 1000, 0
        same = (ref_cost is None and got_cost is None) or (
            ref_cost is not None and got_cost is not None
            and math.isclose(ref_cost, got_cost, rel_tol=TOL_REL, abs_tol=TOL_ABS))
        if not same:
            mismatches.append({"kind": kind, "src": u, "dst": v, "astar_s": ref_cost, "alt_s": got_cost})
        rows.append({"kind": kind, "reachable": ref_cost is not None, "astar_ms": ref_ms, "alt_ms": got_ms,
                     "astar_expanded": ref_exp, "alt_expanded": got_exp, "cost_s": ref_cost, "match": same})
    reachable = [r for r in rows if r["reachable"]]
    return {
        "label": label, "pairs": len(rows), "reachable": len(reachable),
        "unreachable": len(rows) - len(reachable), "mismatches": mismatches,
        "astar_ms": stats([r["astar_ms"] for r in reachable]),
        "alt_ms": stats([r["alt_ms"] for r in reachable]),
        "astar_expanded": stats([float(r["astar_expanded"]) for r in reachable]),
        "alt_expanded": stats([float(r["alt_expanded"]) for r in reachable]),
        "by_kind": {k: {"n": sum(1 for r in reachable if r["kind"] == k),
                        "astar_ms_median": pct([r["astar_ms"] for r in reachable if r["kind"] == k], 0.5),
                        "alt_ms_median": pct([r["alt_ms"] for r in reachable if r["kind"] == k], 0.5)}
                    for k in sorted({r["kind"] for r in reachable})},
        "rows": rows,
    }


def unreachable_case(graph, index) -> dict:
    """Close every road into one junction, then ask for a route to it: both must say 'no route'."""
    from core.exceptions import RouteNotFoundError
    ids = graph.node_ids()
    target = ids[len(ids) // 2]
    src = ids[0]
    closed = []
    for u in ids:
        for e in graph.neighbours(u):
            if e.v == target:
                graph.close_edge(e.u, e.v, e.key)
                closed.append((e.u, e.v, e.key))
    out = {"target": target, "closed_roads": len(closed)}
    from sim.routing import astar
    for name, fn in (("astar", lambda: astar(graph, src, target, None)),
                     ("alt", lambda: alt.alt_route(graph, index, src, target, None))):
        try:
            fn()
            out[name] = "route found (unexpected)"
        except RouteNotFoundError:
            out[name] = "RouteNotFoundError (expected)"
    for u, v, k in closed:
        graph.reopen_edge(u, v, k)
    return out


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--pairs", type=int, default=60)
    p.add_argument("--seed", type=int, default=7)
    args = p.parse_args()
    repo = os.environ.get("RYAN_REPO", "")
    RE.load_ryan(repo)
    from sim.routing import astar
    from sim.traffic import TrafficModel, traffic_rng

    t = time.perf_counter()
    graph = RE._osm_graph(RE.DEFAULT_MAP_CACHE)
    graph_load_s = time.perf_counter() - t
    graph_index.attach(graph)

    t = time.perf_counter()
    index = alt.build_index(graph, cache_dir=ALT_CACHE)
    index_s = time.perf_counter() - t
    rng = random.Random(args.seed)
    pairs = pick_pairs(graph, rng, args.pairs)

    free = run_pairs(graph, index, pairs, None, "free_flow", astar)

    traffic = TrafficModel(graph, traffic_rng(args.seed))
    edges = graph.edge_ids()
    jam_rng = random.Random(args.seed + 1)
    for u, v, k in jam_rng.sample(edges, min(20000, len(edges))):
        traffic.add_jam(u, v, k, jam_rng.uniform(3.0, 5.0), 3600.0)
    congested = run_pairs(graph, index, pairs, traffic, "congested_jams", astar)

    unreach = unreachable_case(graph, index)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "graph": {"junctions": len(graph.node_ids()), "roads": len(graph.edge_ids())},
        "graph_load_s": round(graph_load_s, 2),
        "alt": {"landmarks": index.n_landmarks, "build_or_load_s": round(index_s, 2),
                "memory_mb": round(index.memory_mb(), 1), "fingerprint": index.fingerprint},
        "tolerance": {"relative": TOL_REL, "absolute_s": TOL_ABS},
        "scenarios": [{k: v for k, v in s.items() if k != "rows"} for s in (free, congested)],
        "unreachable": unreach,
        "rows": {"free_flow": free["rows"], "congested_jams": congested["rows"]},
        "jams_added": 20000,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    summary = {s["label"]: {"pairs": s["pairs"], "reachable": s["reachable"],
                            "mismatches": len(s["mismatches"]),
                            "astar_ms_median": round(s["astar_ms"].get("median", 0), 1),
                            "alt_ms_median": round(s["alt_ms"].get("median", 0), 1),
                            "astar_ms_max": round(s["astar_ms"].get("max", 0), 1),
                            "alt_ms_max": round(s["alt_ms"].get("max", 0), 1)} for s in (free, congested)}
    print(json.dumps({"summary": summary, "unreachable": unreach, "index_s": round(index_s, 2),
                      "memory_mb": round(index.memory_mb(), 1)}, indent=1))
    return 0 if not (free["mismatches"] or congested["mismatches"]) else 1


if __name__ == "__main__":
    sys.exit(main())
