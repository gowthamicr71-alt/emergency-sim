# backend/scripts/real_engine_incidents.py   (owner: Gowthami)
"""Write the real-engine incidents (with coordinates) that the hotspot step reads.

    set RYAN_REPO=...
    python scripts/real_engine_incidents.py            (reads data/real_engine/trips.csv)

Coordinates come from Ryan's road graph (the junction where the incident happened), not from the
dashboard. Incidents are counted once per (seed, rate, incident id): every strategy sees the same
incident stream for a seed. Only incidents that were answered (arrived) are written, with status
'closed', because the trip log only holds answered dispatches; unanswered incidents are excluded
and reported in the summary. Rate 6 is the primary operational dataset; rate 25 is an overload
scenario and is written only when asked for.
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.integration import ryan_runner as R  # noqa: E402

FIELDS = ["data_source", "seed", "rate_per_hour", "incident_id", "incident_type", "severity",
          "lat", "lon", "reported_at", "status"]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--trips", default=str(BACKEND / "data" / "real_engine" / "trips.csv"))
    p.add_argument("--out", default=str(BACKEND / "data" / "real_engine" / "incidents_rate6.csv"))
    p.add_argument("--rate", type=float, default=6.0)
    p.add_argument("--ryan-repo", default=os.environ.get("RYAN_REPO", ""))
    p.add_argument("--map-cache", default=str(R.DEFAULT_MAP_CACHE))
    args = p.parse_args(argv)
    if not args.ryan_repo:
        p.error("set RYAN_REPO or pass --ryan-repo")
    ryan = R.import_ryan(args.ryan_repo)
    graph = R.load_graph(ryan, Path(args.map_cache))
    seen: set[tuple[str, str]] = set()
    rows = []
    with open(args.trips, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if float(r["rate_per_hour"]) != args.rate:
                continue
            key = (r["seed"], r["incident_id"])
            if key in seen:
                continue
            seen.add(key)
            lat, lon = graph.position(int(r["incident_node"]))
            rows.append({"data_source": R.DATA_SOURCE, "seed": r["seed"],
                         "rate_per_hour": r["rate_per_hour"], "incident_id": r["incident_id"],
                         "incident_type": r["incident_type"], "severity": r["severity"],
                         "lat": f"{lat:.7f}", "lon": f"{lon:.7f}",
                         "reported_at": r["reported_at"], "status": "closed"})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {len(rows)} answered incidents at rate {args.rate} to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
