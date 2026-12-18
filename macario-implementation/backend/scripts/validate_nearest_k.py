# backend/scripts/validate_nearest_k.py   (owner: Macario)
"""Check the nearest-k shortlist for smart dispatch against Ryan's full smart search (city-wide fleet).

    set RYAN_REPO=C:\\path\\to\\ryan-engine
    python scripts/validate_nearest_k.py --incidents 250 --k 10 --literal 20

Setup: Ryan's city graph, the city-wide fleet (data/stations_city.csv) with every unit idle at its
station (the largest candidate lists), Ryan's incident generator and traffic model (rush hours and
random jams move on with each incident's report time), and the live router (ALT, falling back to
Ryan's astar). For each incident:

  shortlist  nearest_k_smart (the adapter's wrapper): Ryan's SmartStrategy over the k nearest
             suitable units.
  full       what Ryan's SmartStrategy picks from EVERY suitable unit. Computed exactly with one
             reverse Dijkstra from the incident on Ryan's own graph.edge_time(edge, traffic), stopped
             once times pass the shortlist winner's arrival time (no farther unit can win), then
             SmartStrategy's own rule: lowest time x speed_factor, ties to the lowest unit id.
  literal    for the first --literal incidents, Ryan's SmartStrategy really is run over every
             suitable unit (one route search each) to confirm the exact method gives the same answer.

Output: docs/NEAREST_K_VALIDATION.json.
"""
from __future__ import annotations

import argparse
import heapq
import json
import math
import os
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
OUT = BACKEND.parent / "docs" / "NEAREST_K_VALIDATION.json"
CITY_CSV = BACKEND.parent / "data" / "stations_city.csv"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--incidents", type=int, default=250)
    p.add_argument("--k", type=int, default=10)
    p.add_argument("--literal", type=int, default=20)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--rate", type=float, default=12.0, help="generator incidents per hour")
    p.add_argument("--ryan-repo", default=os.environ.get("RYAN_REPO", ""))
    args = p.parse_args(argv)
    if not args.ryan_repo:
        print("RYAN_REPO is not set", file=sys.stderr)
        return 2

    from app.adapters import alt
    from app.adapters import ryan_engine as RE

    RE.load_ryan(args.ryan_repo)
    from core.exceptions import NoUnitAvailableError, RouteNotFoundError
    from core.strategies import SmartStrategy
    from sim.fleet import build_fleet
    from sim.generator import GeneratorConfig, IncidentGenerator
    from sim.routing import astar
    from sim.traffic import TrafficModel

    t0 = time.time()
    cache = RE.DEFAULT_MAP_CACHE
    graph = RE._osm_graph(cache)
    RE.graph_index.attach(graph)
    index = alt.build_index(graph, cache_dir=cache.parent / "alt")
    router = alt.RouterWithFallback(graph, index, astar)
    placed = RE._stations_from_csv(CITY_CSV, graph)
    units, _ = build_fleet(placed)
    traffic = TrafficModel(graph, RE._traffic_rng(args.seed))
    reverse: dict[int, list] = {}
    for node in graph.node_ids():
        for e in graph.neighbours(node):
            reverse.setdefault(e.v, []).append(e)
    print(f"ready in {time.time() - t0:.1f} s: {len(units)} units at {len(placed)} stations", flush=True)

    smart = SmartStrategy()
    short = RE.nearest_k_smart(SmartStrategy(), graph.position, args.k)
    ids = iter(range(1, 10 ** 9))
    gen = IncidentGenerator(graph, args.seed, config=GeneratorConfig(base_rate_per_hour=args.rate,
                                                                    peak_rate_per_hour=args.rate),
                            next_id=lambda: next(ids))
    incidents = []
    horizon = 0.0
    while len(incidents) < args.incidents:
        horizon += 3600.0
        incidents += gen.generate_until(horizon)
    incidents = incidents[:args.incidents]

    def full_choice(inc, candidates, bound_eta):
        """Ryan's SmartStrategy rule over all candidates, exact, via one bounded reverse Dijkstra."""
        at_node: dict[int, list] = {}
        for u in candidates:
            at_node.setdefault(u.current_node, []).append(u)
        min_sf = min(u.speed_factor() for u in candidates)
        limit = bound_eta / min_sf + 1e-6
        best_t = {inc.node_id: 0.0}
        done, heap, reached = set(), [(0.0, inc.node_id)], []
        while heap:
            t, node = heapq.heappop(heap)
            if node in done:
                continue
            if t > limit:
                break
            done.add(node)
            for u in at_node.get(node, ()):
                reached.append((t * u.speed_factor(), u.unit_id, u, t))
            for e in reverse.get(node, ()):
                nt = t + graph.edge_time(e, traffic)
                if nt < best_t.get(e.u, math.inf):
                    best_t[e.u] = nt
                    heapq.heappush(heap, (nt, e.u))
        reached.sort(key=lambda r: (round(r[0], 6), r[1]))
        return reached[0] if reached else None

    rows, agree, literal_checked, literal_agree, mismatch_eta = [], 0, 0, 0, []
    t_short = t_full = 0.0
    for n, inc in enumerate(incidents, 1):
        traffic.update(inc.reported_at)
        candidates = [u for u in units if u.can_handle(inc.type)]
        s0 = time.time()
        try:
            pick = short.choose_unit(inc, units, router, traffic)
        except NoUnitAvailableError:
            rows.append({"incident": inc.id, "result": "no unit reachable"})
            continue
        t_short += time.time() - s0
        short_eta = router(pick.current_node, inc.node_id, traffic).total_time_s * pick.speed_factor()
        s0 = time.time()
        full = full_choice(inc, candidates, short_eta)
        t_full += time.time() - s0
        full_unit, full_eta = full[2], full[0]
        same = full_unit.unit_id == pick.unit_id
        agree += same
        row = {"incident": inc.id, "type": inc.type.name, "reported_at": inc.reported_at,
               "candidates": len(candidates), "shortlist_unit": pick.unit_id, "full_unit": full_unit.unit_id,
               "same": same, "shortlist_eta_s": round(short_eta, 3), "full_eta_s": round(full_eta, 3)}
        if not same:
            mismatch_eta.append(short_eta - full_eta)
        if literal_checked < args.literal:
            lit = smart.choose_unit(inc, units, router, traffic)     # Ryan's SmartStrategy over all units
            literal_checked += 1
            literal_agree += lit.unit_id == full_unit.unit_id
            row["literal_full_unit"] = lit.unit_id
        rows.append(row)
        if n % 25 == 0:
            print(f"{n} incidents: agree {agree}/{n}", flush=True)

    checked = sum(1 for r in rows if "same" in r)
    out = {
        "fleet": "data/stations_city.csv", "units": len(units), "stations": len(placed), "k": args.k,
        "incidents": len(incidents), "checked": checked, "same_unit": agree,
        "agreement_rate": round(agree / checked, 4) if checked else None,
        "literal_full_search_checked": literal_checked, "literal_matches_exact_method": literal_agree,
        "mismatches": {"count": len(mismatch_eta),
                       "extra_eta_s_mean": round(sum(mismatch_eta) / len(mismatch_eta), 2) if mismatch_eta else 0.0,
                       "extra_eta_s_max": round(max(mismatch_eta), 2) if mismatch_eta else 0.0},
        "seconds": {"shortlist_total": round(t_short, 2), "exact_full_total": round(t_full, 2)},
        "setup": {"seed": args.seed, "generator_rate_per_hour": args.rate, "all_units_idle": True,
                  "router": "ALT with astar fallback (live router)", "engine": args.ryan_repo},
        "rows": rows,
    }
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
