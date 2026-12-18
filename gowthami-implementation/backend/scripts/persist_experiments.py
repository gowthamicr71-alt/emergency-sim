# backend/scripts/persist_experiments.py   (owner: Gowthami)
"""Run Ryan's real engine on the city-wide road network and persist every run to PostgreSQL.

    set RYAN_REPO=C:\\path\\to\\emergency-sim-main
    set DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/emergency_sim
    python scripts/persist_experiments.py --seeds 3 --rates 6 25 --hours 2

For every seed, incident rate and strategy (naive, smart) this runs Ryan's SimulationEngine from
midnight for --hours simulated hours, drains the remaining dispatches, and writes the run through
app.integration.db_sync.DbSink (sim_run, incident, dispatch rows). Results are read back by
app.db.crud.kpis_by_strategy, which the dashboard's Results page uses.

Rate 6 per hour is the operational scenario. Rate 25 per hour is an overload scenario: runs are
stored with their own rate, so the Results page can label them separately.
Nothing is synthetic: every row comes from Ryan's engine.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.integration import ryan_runner as R  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seeds", type=int, default=3)
    p.add_argument("--rates", type=float, nargs="+", default=[6.0, 25.0], help="incidents per hour")
    p.add_argument("--hours", type=float, default=2.0, help="simulated hours per run")
    p.add_argument("--ryan-repo", default=os.environ.get("RYAN_REPO", ""))
    p.add_argument("--map-cache", default=str(R.DEFAULT_MAP_CACHE))
    args = p.parse_args(argv)
    if not args.ryan_repo:
        print("RYAN_REPO is not set", file=sys.stderr)
        return 2
    if not os.environ.get("DATABASE_URL"):
        print("DATABASE_URL is not set", file=sys.stderr)
        return 2

    from sqlalchemy import func, select

    from app.db import seed
    from app.db.models import SimRun
    from app.db.session import session_scope
    from app.integration.db_sync import DbSink

    ryan = R.import_ryan(args.ryan_repo)
    t0 = time.time()
    graph = R.load_graph(ryan, Path(args.map_cache))
    print(f"city graph loaded in {time.time() - t0:.1f} s", flush=True)
    print("seed rows:", seed.seed_all(graph), flush=True)

    summary = []
    for rate in args.rates:
        for strategy in ("naive", "smart"):
            for seed_no in range(1, args.seeds + 1):
                engine, _recorder, _log = R.build_engine(ryan, graph, seed=seed_no, strategy=strategy,
                                                         rate_per_hour=rate,
                                                         horizon_s=args.hours * 3600)
                sink = DbSink.start(engine, strategy=strategy, seed=seed_no,
                                    sim_hours=args.hours, rate_per_hour=rate)
                info = R.run_horizon(engine, args.hours * 3600)
                # Let every answered unit finish its scene work, so each dispatch is closed before the
                # next run starts (the database allows one open dispatch per unit).
                for _ in range(20000):
                    snap = engine.snapshot()
                    if snap.completed >= snap.dispatched:
                        break
                    engine.tick(5.0)
                counts = sink.finish()
                summary.append({"run_id": sink.run_id, "rate_per_hour": rate, "strategy": strategy,
                                "seed": seed_no, "reported": info["reported"],
                                "dispatched": info["dispatched"], "arrived": info["arrived"],
                                "stored": counts})
                print(f"run {sink.run_id}: rate {rate:g} {strategy} seed {seed_no}: "
                      f"reported {info['reported']}, dispatched {info['dispatched']}, "
                      f"arrived {info['arrived']}", flush=True)

    with session_scope() as s:
        total_runs = s.execute(select(func.count()).select_from(SimRun)).scalar_one()
    print(json.dumps({"persisted_this_invocation": len(summary), "sim_run_rows_total": total_runs},
                     indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
