# backend/scripts/validate_alt_real_map.py   (owner: Macario)
"""Check ALT routing against Ryan's astar() on the real Bengaluru road graph.

    set RYAN_REPO=C:\\path\\to\\emergency-sim-main
    python scripts/validate_alt_real_map.py --pairs 200 --jams 200 --closures 50

Three scenarios on the same random node pairs:
  free_flow   no traffic
  congestion  --jams random roads with a travel-time factor of 2 to 5 (Ryan's TrafficModel.add_jam)
  closures    --closures random roads closed (the landmark index is built on the full graph first,
              as the adapter requires); every road is reopened afterwards

For each pair the script records whether both routes exist, the absolute cost difference, and the
number of nodes each search settled. Nothing is estimated: every number comes from the two searches.
Output: docs/ALT_VALIDATION.json (paths relative to the project root).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
OUT = BACKEND.parent / "docs" / "ALT_VALIDATION.json"
TOLERANCE_S = 1e-6


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pairs", type=int, default=200)
    p.add_argument("--jams", type=int, default=200)
    p.add_argument("--closures", type=int, default=50)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--ryan-repo", default=os.environ.get("RYAN_REPO", ""))
    args = p.parse_args(argv)
    if not args.ryan_repo:
        print("RYAN_REPO is not set", file=sys.stderr)
        return 2

    from app.adapters import alt
    from app.adapters import ryan_engine as RE

    RE.load_ryan(args.ryan_repo)   # puts Ryan's packages on sys.path; his imports must come after this
    from core.exceptions import RouteNotFoundError
    from sim.routing import astar
    from sim.traffic import TrafficModel, traffic_rng

    cache = RE.DEFAULT_MAP_CACHE
    t0 = time.time()
    graph = RE._osm_graph(cache)
    index = alt.build_index(graph, cache_dir=cache.parent / "alt")
    print(f"graph and ALT index ready in {time.time() - t0:.1f} s "
          f"(landmarks {index.n_landmarks}, index {index.memory_mb():.1f} MB)", flush=True)

    nodes = graph.node_ids()
    edges = graph.edge_ids()
    rng = random.Random(args.seed)
    pairs = [(rng.choice(nodes), rng.choice(nodes)) for _ in range(args.pairs)]

    def run_scenario(name: str, traffic) -> dict:
        rows = []
        for u, v in pairs:
            ref = alt_res = None
            ref_err = alt_err = None
            t_a = time.perf_counter()
            try:
                ref = astar(graph, u, v, traffic)
            except RouteNotFoundError as exc:
                ref_err = str(exc)
            t_ref = time.perf_counter() - t_a
            t_b = time.perf_counter()
            try:
                alt_res = alt.alt_route(graph, index, u, v, traffic)
            except RouteNotFoundError as exc:
                alt_err = str(exc)
            t_alt = time.perf_counter() - t_b
            row = {"src": u, "dst": v, "both_found": ref is not None and alt_res is not None,
                   "both_unreachable": ref is None and alt_res is None,
                   "one_side_only": (ref is None) != (alt_res is None),
                   "ref_s": t_ref, "alt_s": t_alt}
            if ref is not None and alt_res is not None:
                row["abs_diff_s"] = abs(alt_res.total_time_s - ref.total_time_s)
                row["ref_cost_s"] = ref.total_time_s
                row["alt_cost_s"] = alt_res.total_time_s
                row["ref_settled"] = ref.nodes_expanded
                row["alt_settled"] = alt_res.nodes_expanded
            rows.append(row)
        both = [r for r in rows if r["both_found"]]
        diffs = [r["abs_diff_s"] for r in both]
        mism = [r for r in both if r["abs_diff_s"] > TOLERANCE_S]
        settled_ref = [r["ref_settled"] for r in both if r["ref_settled"] is not None]
        settled_alt = [r["alt_settled"] for r in both if r["alt_settled"] is not None]
        return {
            "scenario": name,
            "pairs": len(rows),
            "both_found": len(both),
            "both_unreachable": sum(r["both_unreachable"] for r in rows),
            "one_side_only": sum(r["one_side_only"] for r in rows),
            "cost_mismatches_over_1e-6_s": len(mism),
            "max_abs_cost_diff_s": max(diffs) if diffs else None,
            "mean_ref_settled": (sum(settled_ref) / len(settled_ref)) if settled_ref else None,
            "mean_alt_settled": (sum(settled_alt) / len(settled_alt)) if settled_alt else None,
            "mean_ref_ms": 1000 * sum(r["ref_s"] for r in rows) / len(rows),
            "mean_alt_ms": 1000 * sum(r["alt_s"] for r in rows) / len(rows),
            "all_finite": all(math.isfinite(d) for d in diffs),
        }

    results = []
    results.append(run_scenario("free_flow", None))

    traffic = TrafficModel(graph, traffic_rng(args.seed))
    jam_rng = random.Random(args.seed + 1000)
    jammed = jam_rng.sample(edges, min(args.jams, len(edges)))
    for u, v, k in jammed:
        traffic.add_jam(u, v, k, jam_rng.uniform(2.0, 5.0), 3600.0)
    results.append(run_scenario(f"congestion_{len(jammed)}_roads", traffic))

    closed = jam_rng.sample(edges, min(args.closures, len(edges)))
    for u, v, k in closed:
        graph.close_edge(u, v, k)
    try:
        results.append(run_scenario(f"closures_{len(closed)}_roads", None))
    finally:
        for u, v, k in closed:
            graph.reopen_edge(u, v, k)

    report = {"map": "Bengaluru OSM graph, city box (RE.DEFAULT_MAP_CACHE)",
              "nodes": len(nodes), "edges": len(edges), "landmarks": index.n_landmarks,
              "pairs_per_scenario": args.pairs, "tolerance_s": TOLERANCE_S, "scenarios": results}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
