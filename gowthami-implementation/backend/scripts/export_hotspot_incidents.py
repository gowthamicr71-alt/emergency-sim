# backend/scripts/export_hotspot_incidents.py   (owner: Gowthami)
"""Export the incidents of finished database runs for the hotspot analysis.

    set DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/emergency_sim
    python scripts/export_hotspot_incidents.py          (from backend/)

Writes data/real_engine/hotspot_incidents.csv: one row per incident of every finished run that has a
stored rate. Every row comes from Ryan's engine through DbSink (no fake data). Strategies share an
incident stream per (seed, rate), so the hotspot loader counts each incident once.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

OUT = BACKEND / "data" / "real_engine" / "hotspot_incidents.csv"
FIELDS = ["data_source", "run_id", "strategy", "seed", "rate_per_hour", "start_hour", "day_type",
          "incident_id", "severity", "lat", "lon", "reported_at", "status"]


def main() -> int:
    from sqlalchemy import select

    from app.db.models import Incident, SimRun
    from app.db.session import session_scope

    with session_scope() as s:
        rows = s.execute(
            select(Incident.id, Incident.run_id, Incident.severity, Incident.lat, Incident.lon,
                   Incident.reported_at, SimRun.strategy, SimRun.seed, SimRun.rate_per_hour)
            .join(SimRun, SimRun.id == Incident.run_id)
            .where(SimRun.finished_at.is_not(None), SimRun.rate_per_hour.is_not(None))
            .order_by(SimRun.id, Incident.id)).all()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # Database ids differ between runs, so number the incidents within each run (in arrival order).
    # Naive and smart runs with the same seed and rate share one incident stream, so the same
    # number then identifies the same incident in both runs and the loader counts it once.
    seq: dict[int, int] = {}
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            seq[r.run_id] = seq.get(r.run_id, 0) + 1
            w.writerow({"data_source": "ryan-engine-db", "run_id": r.run_id,
                        "strategy": r.strategy.lower(), "seed": r.seed,
                        "rate_per_hour": f"{r.rate_per_hour:g}", "start_hour": 0,
                        "day_type": "simulated", "incident_id": seq[r.run_id],
                        "severity": r.severity, "lat": r.lat, "lon": r.lon,
                        "reported_at": r.reported_at, "status": "closed"})
    print(f"wrote {len(rows)} incidents to {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
