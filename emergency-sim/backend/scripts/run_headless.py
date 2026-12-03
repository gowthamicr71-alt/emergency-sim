# backend/scripts/run_headless.py
#   python -m scripts.run_headless --mode dataset --hours 12 --rate 18 --seeds 1 2 3 4 5
#   python -m scripts.run_headless --mode compare --hours 4 --seeds 1 2 3 4 5
import argparse
import pandas as pd
from app.config import DATA_DIR
from app.sim.engine import build_engine

def run_one(strategy, seed, hours, rate, start_hour, day_type, use_db, use_ml, dt=10.0):
    eng = build_engine(strategy=strategy, seed=seed, db=use_db, rate_per_hour=rate,
                       start_hour=start_hour, day_type=day_type, use_ml=use_ml)
    for step in range(int(hours * 3600 / dt)):
        eng.tick(dt)
        if eng.db and step % 180 == 0:                     # every 30 sim minutes
            rows = [(u, v, eng.sim_time, f) for u, v, f in eng.traffic.congested_edges(2.0)]
            eng.db.log_traffic(eng.run_id, rows)
    eng.drain(dt)
    if eng.db:
        eng.db.finish_run(eng.run_id)
    return eng

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["dataset", "compare"], required=True)
    ap.add_argument("--hours", type=float, default=4)
    ap.add_argument("--rate", type=float, default=6)
    ap.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3, 4, 5])
    ap.add_argument("--ml", action="store_true", help="smart dispatch uses predict_eta")
    a = ap.parse_args()
    if a.mode == "dataset":
        trips = []
        for seed in a.seeds:                               # cover every hour + weekends
            for start, day in [(0, "weekday"), (12, "weekday"), (6, "weekend")]:
                eng = run_one("smart", seed, a.hours, a.rate, start, day, False, False)
                trips += eng.trip_log
                print(f"seed {seed} {day} from {start}:00 -> {len(eng.trip_log)} trips")
        pd.DataFrame(trips).to_csv(DATA_DIR / "trips.csv", index=False)
        print(len(trips), "trips saved to data/trips.csv")
    else:
        from app.db import crud
        for seed in a.seeds:
            for strategy in ("naive", "smart"):
                eng = run_one(strategy, seed, a.hours, a.rate, 8, "weekday", True, a.ml)
                print(strategy, seed, eng.snapshot()["kpis"])
        for row in crud.kpis_by_strategy():
            print(row)

if __name__ == "__main__":
    main()
