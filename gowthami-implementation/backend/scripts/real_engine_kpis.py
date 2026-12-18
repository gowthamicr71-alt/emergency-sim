# backend/scripts/real_engine_kpis.py   (owner: Gowthami)
"""KPIs from the real-engine dataset, per incident rate and strategy.

    python scripts/real_engine_kpis.py        (reads data/real_engine/trips.csv and runs.csv)

Response time = arrived_at - reported_at. Queue wait = assigned_at - reported_at.
Within 8 min = share of answered incidents with response <= 8 min (all incidents are counted,
unanswered ones count as not answered). ETA MAE = mean |actual_eta_s - baseline_eta_s| on smart
dispatches, where baseline is Ryan's own estimate. Utilisation is TRAVEL-ONLY: busy time is the
drive to the scene (actual_eta_s), because the trip log does not record scene completion.
Rate 6 is the operational dataset; rate 25 is an overload scenario, reported separately.
Seed-level summaries use the 95 % t-interval; the naive-vs-smart comparison is a paired test on seeds.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.analytics import kpis as K  # noqa: E402

DATA = BACKEND / "data" / "real_engine"


def _f(x):
    return float(x) if x not in ("", None) else None


def main() -> int:
    trips = list(csv.DictReader(open(DATA / "trips.csv", newline="", encoding="utf-8")))
    runs = list(csv.DictReader(open(DATA / "runs.csv", newline="", encoding="utf-8")))
    out = {"data_source": "ryan-engine", "rates": {}}
    for rate in ("6.0", "25.0"):
        rate_trips = [t for t in trips if t["rate_per_hour"] == rate]
        rate_runs = [r for r in runs if r["rate_per_hour"] == rate]
        block = {"strategies": {}}
        per_seed_resp = defaultdict(dict)
        for strategy in ("naive", "smart"):
            ts = [t for t in rate_trips if t["strategy"] == strategy]
            rs = [r for r in rate_runs if r["strategy"] == strategy]
            resp = [(_f(t["arrived_at"]) - _f(t["reported_at"])) / 60.0 for t in ts]
            queue = [(_f(t["assigned_at"]) - _f(t["reported_at"])) / 60.0 for t in ts]
            eta_pairs = [(_f(t["actual_eta_s"]), _f(t["baseline_eta_s"])) for t in ts
                         if strategy == "smart" and t["actual_eta_s"] and t["baseline_eta_s"]]
            reported = sum(int(r["reported"]) for r in rs)
            arrived = sum(int(r["arrived"]) for r in rs)
            n_units = 18  # data/stations.csv: 9 stations, 18 units
            # Unit-time available over all runs of this strategy: units x simulated seconds per run.
            available_s = n_units * sum(float(r["sim_end_s"]) for r in rs)
            busy = sum(_f(t["actual_eta_s"]) for t in ts if t["actual_eta_s"])
            for r in rs:
                per_seed_resp[strategy][int(r["seed"])] = float(r["mean_response_min"])
            block["strategies"][strategy] = {
                "runs": len(rs),
                "incidents_reported": reported,
                "incidents_answered": arrived,
                "unanswered_share": round(1 - arrived / reported, 4) if reported else None,
                "avg_response_min": round(K.average(resp), 3),
                "p90_response_min": round(K.percentile(resp, 90), 3),
                "within_8_min_share": round(K.share_within(resp, K.RESPONSE_TARGET_MIN), 4),
                "avg_queue_wait_min": round(K.average(queue), 3),
                "eta_mae_s": round(K.eta_mae(eta_pairs), 3) if eta_pairs else None,
                "travel_utilisation": round(busy / available_s, 4) if available_s else None,
                "run_mean_response_min_ci95": K.summarise(
                    [float(r["mean_response_min"]) for r in rs]).as_dict(),
            }
        seeds = sorted(set(per_seed_resp["naive"]) & set(per_seed_resp["smart"]))
        pc = K.paired_comparison([per_seed_resp["naive"][s] for s in seeds],
                                 [per_seed_resp["smart"][s] for s in seeds])
        block["paired_naive_minus_smart_mean_response_min"] = {
            "n_seeds": pc.n_pairs, "mean_difference": pc.mean_difference,
            "ci95_low": pc.ci_low, "ci95_high": pc.ci_high, "p_value": pc.p_value,
        }
        block["scenario"] = "operational (all runs drained)" if rate == "6.0" else \
            "overload stress test (runs did not drain; response reflects answered incidents only)"
        out["rates"][rate] = block
    (DATA / "kpis.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
