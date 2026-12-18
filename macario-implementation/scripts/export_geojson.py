"""Write data/stations.geojson and data/roads.geojson for QGIS.

    python scripts/export_geojson.py            (from macario-implementation/)

stations.geojson comes from data/stations.csv (ILLUSTRATIVE locations).
roads.geojson is the fake engine's SYNTHETIC grid, not real streets. When Ryan's
OpenStreetMap graph is merged, export from that instead (see gis/README.md).

GeoJSON coordinates are [lon, lat] (RFC 7946), the opposite of the snapshot's [lat, lon].
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.fake_engine import SyntheticRoadGraph  # noqa: E402


def stations_geojson(csv_path: Path) -> dict:
    features = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            features.append({
                "type": "Feature",
                "geometry": {"type": "Point",
                             "coordinates": [float(row["lon"]), float(row["lat"])]},
                "properties": {"station_id": int(row["station_id"]), "name": row["name"],
                               "type": row["type"], "units": int(row["units"]),
                               "data_status": "illustrative"},
            })
    return {"type": "FeatureCollection", "name": "stations", "features": features}


def roads_geojson(graph: SyntheticRoadGraph) -> dict:
    features = []
    for u, nbrs in sorted(graph.adj.items()):
        for v, (length_m, base_s) in sorted(nbrs.items()):
            if u < v:                                   # one feature per two-way road
                (la1, lo1), (la2, lo2) = graph.pos[u], graph.pos[v]
                features.append({
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": [[lo1, la1], [lo2, la2]]},
                    "properties": {"u": u, "v": v, "length_m": round(length_m, 1),
                                   "base_s": round(base_s, 1), "data_status": "synthetic"},
                })
    return {"type": "FeatureCollection", "name": "roads_synthetic_grid", "features": features}


def main() -> None:
    data = ROOT / "data"
    (data / "stations.geojson").write_text(
        json.dumps(stations_geojson(data / "stations.csv"), indent=1), encoding="utf-8")
    (data / "roads.geojson").write_text(
        json.dumps(roads_geojson(SyntheticRoadGraph())), encoding="utf-8")
    hotspots = data / "hotspots.geojson"
    if not hotspots.exists():                           # never overwrite Gowthami's real output
        hotspots.write_text(json.dumps({"type": "FeatureCollection", "name": "hotspots",
                                        "features": []}), encoding="utf-8")
    print("wrote", ", ".join(p.name for p in sorted(data.glob("*.geojson"))))


if __name__ == "__main__":
    main()
