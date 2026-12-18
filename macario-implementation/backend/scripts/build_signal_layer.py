# backend/scripts/build_signal_layer.py   (owner: Macario)
"""Build the real traffic-signal layer for the city graph, with provenance.

    ENGINE=ryan RYAN_REPO=<folder with Ryan's sim/ and core/> python scripts/build_signal_layer.py

Source: OpenStreetMap nodes tagged highway=traffic_signals, taken from the city road graph cache
(no live Overpass query). Each signal is validated (inside the city box, finite coordinates,
no duplicate OSM ids) and associated with the nearest junction of Ryan's city graph when that
junction is within ASSOCIATION_M metres. Signals further away are kept but marked unassociated.

Outputs (Macario's data folder):
  signals_osm.geojson      one Point per signal, real locations (never simulated states)
  signals_provenance.json  sources tried, status, licence and attribution, counts

Signal timing is NOT simulated: no real-time signal data was available, so the layer shows
where signals are, not what state they are in.
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.adapters import ryan_engine as RE  # noqa: E402
from app.adapters import graph_index  # noqa: E402

SIGNAL_CACHE = Path(os.environ.get("SIGNAL_CACHE", str(BACKEND.parents[1] / "maps-cache" / "signals")))
SIGNAL_JSON = SIGNAL_CACHE / "osm_signal_nodes_city.json"
OUT_DIR = BACKEND.parent / "data"
ASSOCIATION_M = 50.0
ATTRIBUTION = "Map data (c) OpenStreetMap contributors, ODbL 1.0"


def _in_box(lat: float, lon: float, box: dict) -> bool:
    return box["south"] <= lat <= box["north"] and box["west"] <= lon <= box["east"]


def _metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    from app.fake_engine import haversine_m
    return haversine_m(a, b)


def main() -> int:
    repo = os.environ.get("RYAN_REPO", "")
    RE.load_ryan(repo)
    raw = json.loads(SIGNAL_JSON.read_text(encoding="utf-8"))
    retrieved = datetime.fromtimestamp(SIGNAL_JSON.stat().st_mtime, tz=timezone.utc).date().isoformat()

    seen: set[int] = set()
    valid, rejected = [], {"duplicate_osm_id": 0, "non_finite": 0, "outside_city_box": 0}
    for row in raw:
        osm_id = int(row["osmid"])
        lat, lon = float(row["lat"]), float(row["lon"])
        if osm_id in seen:
            rejected["duplicate_osm_id"] += 1
            continue
        if not (math.isfinite(lat) and math.isfinite(lon)):
            rejected["non_finite"] += 1
            continue
        if not _in_box(lat, lon, RE.CITY_BOX):
            rejected["outside_city_box"] += 1
            continue
        seen.add(osm_id)
        valid.append((osm_id, lat, lon))

    graph = RE._osm_graph(RE.DEFAULT_MAP_CACHE)
    graph_index.attach(graph)

    features = []
    associated = 0
    gaps = []
    for osm_id, lat, lon in valid:
        node = graph.nearest_node(lat, lon)
        j_lat, j_lon = graph.position(node)
        gap = _metres((lat, lon), (j_lat, j_lon))
        ok = gap <= ASSOCIATION_M
        associated += ok
        gaps.append(gap)
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {
                "kind": "traffic_signal", "state": "real_location_timing_not_simulated",
                "source": "OpenStreetMap", "osm_id": osm_id, "attribution": ATTRIBUTION,
                "junction_node": int(node), "junction_lat": j_lat, "junction_lon": j_lon,
                "distance_to_junction_m": round(gap, 1), "associated": ok,
                "retrieved": retrieved,
            },
        })

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "signals_osm.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, indent=1), encoding="utf-8")
    gaps_sorted = sorted(gaps)
    provenance = {
        "layer": "traffic_signals",
        "sources": [
            {
                "name": "OpenCity Bengaluru traffic signal data",
                "url": "https://data.opencity.in/dataset/bengaluru-city-traffic-signal-data",
                "status": "attempted; HTTP 403 on automated access; NOT used",
                "note": "Not bypassed. Supply the dataset files manually to replace the OSM fallback. "
                        "Licence not verified because the dataset page could not be read.",
            },
            {
                "name": "OpenStreetMap highway=traffic_signals",
                "source_file": "maps-cache/signals/osm_signal_nodes_city.json",
                "status": "used (fallback and supplement)",
                "retrieved": retrieved,
                "licence": "ODbL 1.0", "attribution": ATTRIBUTION,
                "method": "extracted from the cached city road graph, no live Overpass query",
            },
        ],
        "signals_in_source": len(raw),
        "signals_written": len(valid),
        "rejected": rejected,
        "associated_within_m": ASSOCIATION_M,
        "associated": associated,
        "unassociated": len(valid) - associated,
        "distance_to_junction_m": {
            "median": round(gaps_sorted[len(gaps_sorted) // 2], 1) if gaps_sorted else None,
            "max": round(gaps_sorted[-1], 1) if gaps_sorted else None,
        },
        "coverage_caveat": "OSM tags are incomplete; this is not a complete census of signals in Bengaluru.",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (OUT_DIR / "signals_provenance.json").write_text(json.dumps(provenance, indent=2), encoding="utf-8")
    print(json.dumps({k: provenance[k] for k in ("signals_in_source", "signals_written", "rejected",
                                                  "associated", "unassociated")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
