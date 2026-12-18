# backend/scripts/run_real_engine.py   (owner: Gowthami)
"""Generate the ETA training data and the dispatch statistics from Ryan's real engine.

    set RYAN_REPO=C:\\path\\to\\emergency-sim-main
    python scripts/run_real_engine.py --seeds 30 --rates 6 25 --hours 24

For every seed, rate and strategy (naive, smart) it runs Ryan's SimulationEngine from midnight
for --hours simulated hours, then drains the remaining dispatches. Outputs, all under data/real_engine/:

  trips.csv       one row per completed dispatch, with the features known at dispatch time
                  and the actual ETA (arrived_at - assigned_at)
  runs.csv        one row per run: incidents, answers, response-time statistics
  provenance.json what was run, with which code, data and limits

Nothing here is synthetic: every number comes from Ryan's engine on the OpenStreetMap network
of the stations' area. The fake engine is not used.

Limitations (also written to provenance.json):
* Simulation time starts at midnight of day 0 and Ryan's engine has no weekday, so weekend
  traffic is not simulated. is_weekend is 0 for every row.
* Ryan's traffic model has no traffic signals, so n_signals is 0 for every row.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.analytics import kpis as K  # noqa: E402
from app.integration import ryan_runner as R  # noqa: E402

DATA_OUT = BACKEND / "data" / "real_engine"
STRATEGIES = ("naive", "smart")
RUN_FIELDS = ("data_source", "strategy", "rate_per_hour", "seed", "reported", "dispatched", "arrived",
              "unanswered", "mean_response_min", "within_8_min", "reroutes", "returned_home",
              "fallbacks", "drained", "sim_end_s")


def run_one(ryan: dict, graph, *, seed: int, strategy: str, rate: float, hours: float,
            csv_path: Path):
    # Incidents stop at the horizon; the drain only finishes work already dispatched.
    engine, recorder, logger = R.build_engine(ryan, graph, seed=seed, strategy=strategy,
                                              rate_per_hour=rate, csv_path=csv_path,
                                              horizon_s=hours * 3600.0)
    info = R.run_horizon(engine, hours * 3600.0)
    responses_min = [s / 60.0 for s in engine.response_times()]
    reported, arrived = info["reported"], info["arrived"]
    run = {
        "data_source": R.DATA_SOURCE, "strategy": strategy, "rate_per_hour": rate, "seed": seed,
        "reported": reported, "dispatched": info["dispatched"], "arrived": arrived,
        "unanswered": reported - arrived,
        "mean_response_min": K.average(responses_min),
        "within_8_min": K.share_within(responses_min, K.RESPONSE_TARGET_MIN),
        "reroutes": info["reroutes"], "returned_home": recorder.returned,
        "fallbacks": logger.fallbacks, "drained": info["drained"], "sim_end_s": info["sim_end_s"],
    }
    return run, recorder.finished_rows()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--seeds", type=int, default=30)
    p.add_argument("--rates", type=float, nargs="+", default=[6.0, 25.0], help="incidents per hour")
    p.add_argument("--hours", type=float, default=24.0, help="simulated hours per run")
    p.add_argument("--ryan-repo", default=os.environ.get("RYAN_REPO", ""))
    p.add_argument("--stations", default=str(R.DEFAULT_STATIONS_CSV))
    p.add_argument("--map-cache", default=str(R.DEFAULT_MAP_CACHE))
    p.add_argument("--out", default=str(DATA_OUT))
    args = p.parse_args(argv)
    if not args.ryan_repo:
        p.error("set RYAN_REPO or pass --ryan-repo (the folder with Ryan's sim/ and core/)")
    if args.seeds < 1 or args.hours <= 0 or any(r < 0 for r in args.rates):
        p.error("seeds >= 1, hours > 0 and rates >= 0 are required")

    ryan = R.import_ryan(args.ryan_repo)
    graph = R.load_graph(ryan, Path(args.map_cache))
    csv_path = Path(args.stations)
    out = Path(args.out)
    all_trips: list[dict] = []
    runs: list[dict] = []
    for rate in args.rates:
        for seed in range(1, args.seeds + 1):
            for strategy in STRATEGIES:
                run, trips = run_one(ryan, graph, seed=seed, strategy=strategy, rate=rate,
                                     hours=args.hours, csv_path=csv_path)
                runs.append(run)
                all_trips.extend(trips)
                print(f"rate {rate:>5} seed {seed:>3} {strategy:<6} reported={run['reported']} "
                      f"arrived={run['arrived']} mean={run['mean_response_min']:.2f} min "
                      f"fallbacks={run['fallbacks']}", flush=True)

    n_trips = R.write_trips(out / "trips.csv", all_trips)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "runs.csv").open("w", newline="", encoding="utf-8") as fh:
        import csv
        writer = csv.DictWriter(fh, fieldnames=RUN_FIELDS)
        writer.writeheader()
        writer.writerows(runs)
    provenance = {
        "data_source": R.DATA_SOURCE,
        "engine": "Ryan SimulationEngine (sim/, core/) from RYAN_REPO, unmodified",
        # Which copy of Ryan's engine produced these rows (the folder name, plus its SOURCE.txt note if present).
        "ryan_repo_name": Path(args.ryan_repo).name,
        "ryan_source_note": ((Path(args.ryan_repo) / "SOURCE.txt").read_text(encoding="utf-8-sig").strip().splitlines()[:3]
                             if (Path(args.ryan_repo) / "SOURCE.txt").exists() else None),
        "map": {"bounding_box": R.MAP_BOX, "junctions": len(graph.node_ids()),
                "roads": len(graph.edge_ids())},
        "stations_csv": str(csv_path.name),
        "seeds": args.seeds, "rates_per_hour": args.rates, "simulated_hours_per_run": args.hours,
        "strategies": list(STRATEGIES),
        "incident_mix": R.TYPE_PROBABILITIES, "mean_service_minutes": R.SERVICE_MINUTES,
        "peak_multiplier": R.PEAK_MULTIPLIER,
        "trips_written": n_trips, "runs_written": len(runs),
        "eta_hook_fallbacks": sum(r["fallbacks"] for r in runs),
        "limitations": [
            "Simulation starts at midnight of day 0; no weekday or weekend traffic is simulated.",
            "Ryan's traffic model has no traffic signals; n_signals is 0 for every row.",
            "actual_eta_s is arrived_at minus assigned_at, in simulation seconds.",
        ],
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (out / "provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    print(f"wrote {n_trips} trips and {len(runs)} runs to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
