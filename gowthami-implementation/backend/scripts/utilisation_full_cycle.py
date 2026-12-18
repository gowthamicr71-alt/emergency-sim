# backend/scripts/utilisation_full_cycle.py   (owner: Gowthami; added 2026-12-16)
"""Unit utilisation from dispatch until the unit is back home, from Ryan's own engine output.

    set RYAN_REPO=C:\\path\\to\\ryan-engine
    python scripts/utilisation_full_cycle.py --seeds 3 --rate 6 --hours 2

Two numbers per run, both from Ryan's unmodified SimulationEngine:

* lower_bound: sum(completed_at - assigned_at) over Ryan's DispatchRecords / (units x interval).
  This is the definition in app/analytics/kpis.py; it leaves out the drive home.
* full_cycle: time each unit spends in any status other than IDLE (EN_ROUTE, ON_SCENE, RETURNING),
  read from the engine snapshot after every tick / (units x interval). A unit is IDLE only once it
  is back at its station, so this covers dispatch to return home.

Why snapshots: Ryan's canonical engine (commit 980e6d6) does not record the return-home time in
its DispatchRecord (it ends at completed_at) and does not call a recorder when a unit gets home.
The snapshot status is the engine's own state. Resolution is one tick (default 5 s) per status
change. The interval runs from 0 until every unit is IDLE after the horizon (all work finished).
Nothing is written to a database.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.integration import ryan_runner as R  # noqa: E402


def one_run(ryan, graph, *, seed: int, strategy: str, rate: float, hours: float, tick_s: float,
            cap_s: float) -> dict:
    horizon_s = hours * 3600.0
    engine, _recorder, _logger = R.build_engine(ryan, graph, seed=seed, strategy=strategy,
                                                rate_per_hour=rate, horizon_s=horizon_s)
    busy = {u.unit_id: 0.0 for u in engine.snapshot().units}
    returns = 0
    prev = {u.unit_id: u.status.value for u in engine.snapshot().units}
    t = 0.0
    while True:
        snap = engine.tick(tick_s)
        t = snap.now_s
        for u in snap.units:
            status = u.status.value
            if status != "IDLE":
                busy[u.unit_id] += tick_s
            if prev[u.unit_id] == "RETURNING" and status == "IDLE":
                returns += 1
            prev[u.unit_id] = status
        all_home = all(u.status.value == "IDLE" for u in snap.units)
        if t >= horizon_s and snap.queue_length == 0 and all_home:
            break
        if t >= horizon_s + cap_s:
            break
    records = engine.records()
    n_units = len(busy)
    lower = sum(r.completed_at - r.assigned_at for r in records if r.completed_at is not None)
    full = sum(busy.values())
    snap = engine.snapshot()
    return {
        "strategy": strategy, "seed": seed, "rate_per_hour": rate, "horizon_s": horizon_s,
        "interval_s": t, "units": n_units, "reported": snap.reported, "dispatched": snap.dispatched,
        "completed": snap.completed, "returns_home": returns,
        "all_units_home_at_end": all(u.status.value == "IDLE" for u in snap.units),
        "busy_s_lower_bound": lower, "busy_s_full_cycle": full,
        "utilisation_lower_bound": lower / (n_units * t),
        "utilisation_full_cycle": full / (n_units * t),
        "return_leg_share_of_busy": (full - lower) / full if full else None,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seeds", type=int, default=3)
    p.add_argument("--rate", type=float, default=6.0)
    p.add_argument("--hours", type=float, default=2.0)
    p.add_argument("--tick", type=float, default=5.0)
    p.add_argument("--drain-cap-hours", type=float, default=6.0)
    p.add_argument("--ryan-repo", default=os.environ.get("RYAN_REPO", ""))
    p.add_argument("--map-cache", default=str(R.DEFAULT_MAP_CACHE))
    p.add_argument("--out", default=str(BACKEND / "data" / "city_wide" / "utilisation_full_cycle.json"))
    args = p.parse_args(argv)
    if not args.ryan_repo:
        print("RYAN_REPO is not set", file=sys.stderr)
        return 2
    cache = Path(args.map_cache)
    if not (cache / "cache" / "graph.graphml").exists():
        print(f"no cached road graph under {cache}; this script does not download the map", file=sys.stderr)
        return 2
    ryan = R.import_ryan(args.ryan_repo)
    t0 = time.time()
    graph = R.load_graph(ryan, cache)
    print(f"city graph loaded in {time.time() - t0:.1f} s", flush=True)
    runs = []
    for seed in range(1, args.seeds + 1):
        for strategy in ("naive", "smart"):
            r = one_run(ryan, graph, seed=seed, strategy=strategy, rate=args.rate, hours=args.hours,
                        tick_s=args.tick, cap_s=args.drain_cap_hours * 3600.0)
            runs.append(r)
            print(f"{strategy:5s} seed {seed}: lower bound {r['utilisation_lower_bound']:.4f}, "
                  f"full cycle {r['utilisation_full_cycle']:.4f}, returns {r['returns_home']}, "
                  f"all home {r['all_units_home_at_end']}", flush=True)
    out = {
        "data_source": "ryan-engine", "ryan_repo_name": Path(args.ryan_repo).name,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "method": __doc__[__doc__.index("Two numbers per run"):].strip(),
        "tick_s": args.tick, "runs": runs,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("written", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
