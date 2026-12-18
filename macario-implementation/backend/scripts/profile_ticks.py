# backend/scripts/profile_ticks.py   (owner: Macario)
"""Profile how long each engine tick takes, and what the slowest ticks spent their time on.

    set RYAN_REPO=<folder with Ryan's core/ and sim/>
    python scripts/profile_ticks.py --strategy smart --hours 1 --seed 1

Each tick is timed. Route searches (the ALT router) and garbage-collection pauses that happen inside a tick
are timed separately, so a slow tick can be attributed. Nothing is estimated: every number is a measurement
from this run.

Output: docs/benchmarks/tick_profile.json
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import statistics
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
OUT = BACKEND.parent / "docs" / "benchmarks" / "tick_profile.json"

from app.adapters import alt  # noqa: E402

try:
    import psutil
except ImportError:   # memory figures are reported only when psutil is installed
    psutil = None

router_calls: list[float] = []   # ms per route search in the current tick
gc_ms = [0.0]                    # ms spent in garbage collection in the current tick
_gc_start = [0.0]
_orig_call = alt.RouterWithFallback.__call__


def _timed_call(self, src, dst, traffic=None):
    t = time.perf_counter()
    try:
        return _orig_call(self, src, dst, traffic)
    finally:
        router_calls.append((time.perf_counter() - t) * 1000)


alt.RouterWithFallback.__call__ = _timed_call


def _gc_callback(phase, info):
    if phase == "start":
        _gc_start[0] = time.perf_counter()
    else:
        gc_ms[0] += (time.perf_counter() - _gc_start[0]) * 1000


def _pct(values: list[float], p: float) -> float:
    s = sorted(values)
    return s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", default="smart", choices=["naive", "smart"])
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--rate", type=float, default=6.0)
    ap.add_argument("--hours", type=float, default=1.0)
    ap.add_argument("--dt", type=float, default=1.0, help="simulated seconds per tick")
    args = ap.parse_args()

    from app.adapters.ryan_engine import build_ryan_engine
    repo = os.environ.get("RYAN_REPO", "")
    if not repo:
        raise SystemExit("Set RYAN_REPO to the folder that contains Ryan's core/ and sim/.")

    t0 = time.perf_counter()
    adapter = build_ryan_engine(strategy=args.strategy, seed=args.seed, rate_per_hour=args.rate, ryan_repo=repo)
    build_s = time.perf_counter() - t0

    proc = psutil.Process() if psutil else None
    rss_mb = lambda: proc.memory_info().rss / 2**20 if proc else None  # noqa: E731
    rss_after_build = rss_mb()
    rss_peak = rss_after_build or 0.0

    gc.callbacks.append(_gc_callback)
    n_ticks = int(args.hours * 3600 / args.dt)
    rows = []
    for i in range(n_ticks):
        router_calls.clear()
        gc_ms[0] = 0.0
        t = time.perf_counter()
        adapter.tick(args.dt)
        tick_ms = (time.perf_counter() - t) * 1000
        rows.append({"tick": i, "tick_ms": tick_ms, "route_searches": len(router_calls),
                     "route_ms": sum(router_calls), "gc_ms": gc_ms[0]})
        if proc:
            rss_peak = max(rss_peak, rss_mb())
    gc.callbacks.remove(_gc_callback)
    rss_end = rss_mb()

    tick_ms = [r["tick_ms"] for r in rows]
    with_search = [r["tick_ms"] for r in rows if r["route_searches"]]
    without = [r["tick_ms"] for r in rows if not r["route_searches"]]
    slowest = sorted(rows, key=lambda r: r["tick_ms"], reverse=True)[:10]
    summary = {
        "strategy": args.strategy, "seed": args.seed, "rate_per_hour": args.rate,
        "simulated_hours": args.hours, "dt_sim_s": args.dt, "ticks": len(rows),
        "build_engine_s": round(build_s, 2),
        "tick_ms": {"mean": round(statistics.fmean(tick_ms), 3), "median": round(statistics.median(tick_ms), 3),
                    "p99": round(_pct(tick_ms, 99), 3), "max": round(max(tick_ms), 3)},
        "ticks_with_route_search": len(with_search),
        "mean_tick_ms_with_search": round(statistics.fmean(with_search), 3) if with_search else None,
        "mean_tick_ms_without_search": round(statistics.fmean(without), 3) if without else None,
        "total_route_searches": sum(r["route_searches"] for r in rows),
        "total_route_ms": round(sum(r["route_ms"] for r in rows), 1),
        "total_gc_ms": round(sum(r["gc_ms"] for r in rows), 1),
        "rss_mb": None if not proc else {"after_build": round(rss_after_build, 1),
                                         "peak_during_run": round(rss_peak, 1),
                                         "end": round(rss_end, 1)},
        "slowest_ticks": [{"tick": r["tick"], "tick_ms": round(r["tick_ms"], 3),
                           "route_searches": r["route_searches"], "route_ms": round(r["route_ms"], 3),
                           "gc_ms": round(r["gc_ms"], 3)} for r in slowest],
        "note": "Single run, single machine, shared CPU with other jobs. Timings vary between runs.",
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
