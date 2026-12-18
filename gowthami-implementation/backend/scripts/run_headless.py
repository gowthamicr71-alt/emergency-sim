# backend/scripts/run_headless.py   (owner: Gowthami)
"""Run the simulation without the web server and write results to data/.

    python scripts/run_headless.py dataset   --seeds 30 --horizon-s 7200
    python scripts/run_headless.py compare   --seeds 30 --horizon-s 7200 --rate 6
    python scripts/run_headless.py compare   --seeds 30 --horizon-s 7200 --rate 25

dataset : for every seed, runs both strategies in three blocks that cover all hours and a
          weekend (start 00:00 weekday, 12:00 weekday, 06:00 weekend). Writes data/trips.csv
          (one row per completed trip: features known at dispatch plus the actual ETA),
          data/runs.csv (one row per run) and data/incidents.csv (one row per incident).
compare : runs both strategies at 08:00 weekday on each seed (same seed = same incident stream),
          prints KPIs with 95 % t-intervals and a paired t-test, and writes
          data/comparison_summary_rate<N>.json.

Everything here is SYNTHETIC: the FakeEngine is a development stand-in for the real road network and
simulation. Labelled as such in every output file.

This script does not write to PostgreSQL. Logging runs to the database needs the real engine's
hooks, so it is not implemented here.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.analytics import kpis as K  # noqa: E402
from app.fake_engine import FakeEngine  # noqa: E402

DATA = BACKEND / "data"
DATA_SOURCE = "synthetic-fake-engine"
STRATEGIES = ("naive", "smart")
# (start hour, day type): covers night, daytime and a weekend, as the guide asks.
DATASET_BLOCKS = ((0, "weekday"), (12, "weekday"), (6, "weekend"))
COMPARE_BLOCK = ((8, "weekday"),)

TRIP_COLUMNS = ["data_source", "strategy", "seed", "start_hour", "day_type", "unit_type", "route_km",
                "n_junctions", "hour", "is_weekend", "mean_congestion", "n_signals", "astar_eta_s",
                "actual_eta_s"]
RUN_COLUMNS = ["data_source", "strategy", "seed", "start_hour", "day_type", "incidents", "answered",
               "unanswered", "mean_response_min", "within_8_min", "travel_busy_s", "units",
               "horizon_s", "travel_utilisation"]
INCIDENT_COLUMNS = ["data_source", "strategy", "seed", "start_hour", "day_type", "incident_id",
                    "type_name", "severity", "lat", "lon", "reported_at", "status"]


def run_one(strategy: str, seed: int, rate_per_hour: float, horizon_s: float,
            start_hour: int = 8, day_type: str = "weekday") -> FakeEngine:
    """One simulated run: generate incidents for horizon_s, then drain until everything closes."""
    eng = FakeEngine(strategy=strategy, seed=seed, rate_per_hour=rate_per_hour,
                     start_hour=start_hour, day_type=day_type)
    end = eng.sim_time + horizon_s
    while eng.sim_time < end:
        eng.tick(1.0)
    eng.drain(dt=10.0, max_sim_s=6 * 3600)
    return eng


def run_summary(eng: FakeEngine, seed: int, horizon_s: float, start_hour: int, day_type: str) -> dict:
    responses_min = [s / 60.0 for s in eng._response_s]
    busy = sum(t["actual_eta_s"] for t in eng.trip_log)
    n_units = len(eng.vehicles)
    incidents = len(eng.incidents)
    answered = len(responses_min)
    return {
        "data_source": DATA_SOURCE, "strategy": eng.strategy, "seed": seed,
        "start_hour": start_hour, "day_type": day_type,
        "incidents": incidents, "answered": answered, "unanswered": incidents - answered,
        "mean_response_min": K.average(responses_min),
        "within_8_min": K.share_within(responses_min, K.RESPONSE_TARGET_MIN),
        # TRAVEL-ONLY: counts drive time to the scene, not scene time or the return trip.
        # The documented KPI (assigned to completed) needs completion times the trip log lacks.
        "travel_busy_s": busy, "units": n_units, "horizon_s": horizon_s,
        "travel_utilisation": K.utilisation(busy, n_units, horizon_s) if n_units else float("nan"),
    }


def run_all(seeds: int, rate: float, horizon_s: float, blocks=COMPARE_BLOCK, strategies=STRATEGIES):
    trips, runs, incidents = [], [], []
    for seed in range(1, seeds + 1):
        for start_hour, day_type in blocks:
            for strategy in strategies:
                eng = run_one(strategy, seed, rate, horizon_s, start_hour, day_type)
                for t in eng.trip_log:
                    row = {k: t.get(k) for k in TRIP_COLUMNS
                           if k not in ("data_source", "start_hour", "day_type")}
                    row.update({"data_source": DATA_SOURCE, "start_hour": start_hour,
                                "day_type": day_type})
                    trips.append(row)
                for inc in eng.incidents.values():
                    incidents.append({"data_source": DATA_SOURCE, "strategy": strategy, "seed": seed,
                                      "start_hour": start_hour, "day_type": day_type,
                                      "incident_id": inc.incident_id, "type_name": inc.type_name,
                                      "severity": inc.severity, "lat": inc.lat, "lon": inc.lon,
                                      "reported_at": inc.reported_at, "status": inc.status})
                runs.append(run_summary(eng, seed, horizon_s, start_hour, day_type))
                print(f"seed {seed:>3} {day_type:<7} {start_hour:02d}:00 {strategy:<6} "
                      f"incidents={runs[-1]['incidents']} answered={runs[-1]['answered']} "
                      f"trips={len(eng.trip_log)}", flush=True)
    return trips, runs, incidents


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns)
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in columns})


def dataset(args) -> int:
    trips, runs, incidents = run_all(args.seeds, args.rate, args.horizon_s, blocks=DATASET_BLOCKS)
    write_csv(DATA / "trips.csv", trips, TRIP_COLUMNS)
    write_csv(DATA / "runs.csv", runs, RUN_COLUMNS)
    write_csv(DATA / "incidents.csv", incidents, INCIDENT_COLUMNS)
    print(f"wrote {len(trips)} trips, {len(runs)} runs, {len(incidents)} incidents to data/")
    return 0


def compare(args) -> int:
    _, runs, _ = run_all(args.seeds, args.rate, args.horizon_s, blocks=COMPARE_BLOCK)
    report = {"data_source": DATA_SOURCE, "seeds": args.seeds, "rate_per_hour": args.rate,
              "horizon_s": args.horizon_s, "start": "08:00 weekday", "strategies": {}}
    for strategy in STRATEGIES:
        rs = [r for r in runs if r["strategy"] == strategy]
        report["strategies"][strategy] = {
            "mean_response_min": K.summarise([r["mean_response_min"] for r in rs]).as_dict(),
            "within_8_min": K.summarise([r["within_8_min"] for r in rs]).as_dict(),
            "travel_utilisation": K.summarise([r["travel_utilisation"] for r in rs]).as_dict(),
            "unanswered": K.summarise([r["unanswered"] for r in rs]).as_dict(),
        }
    naive = [r["mean_response_min"] for r in runs if r["strategy"] == "naive"]
    smart = [r["mean_response_min"] for r in runs if r["strategy"] == "smart"]
    pc = K.paired_comparison(naive, smart)  # naive - smart: positive means smart is faster
    report["paired_mean_response_naive_minus_smart"] = pc.__dict__
    DATA.mkdir(parents=True, exist_ok=True)
    # One file per rate, so a second run does not overwrite the first.
    out = DATA / f"comparison_summary_rate{int(args.rate)}.json"
    out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print("wrote", out)
    print(json.dumps(report, indent=2, default=str))
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", choices=["dataset", "compare"])
    p.add_argument("--seeds", type=int, default=30)
    p.add_argument("--rate", type=float, default=6.0, help="incidents per hour")
    p.add_argument("--horizon-s", type=float, default=7200.0)
    args = p.parse_args(argv)
    if args.seeds < 1 or args.horizon_s <= 0 or args.rate < 0:
        p.error("seeds >= 1, horizon-s > 0, rate >= 0 required")
    return dataset(args) if args.mode == "dataset" else compare(args)


if __name__ == "__main__":
    sys.exit(main())
