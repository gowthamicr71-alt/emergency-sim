# backend/app/ml/hotspots.py   (owner: Gowthami)
"""Find incident hotspots from the Ryan-engine incidents of finished database runs.

    python scripts/export_hotspot_incidents.py   (writes data/real_engine/hotspot_incidents.csv)
    python -m app.ml.hotspots                    (from backend/)

Two methods, both reported:
  * K-Means on metre-scaled coordinates. k is chosen from an elbow on the inertia curve
    (largest distance from the straight line between the first and last points).
  * DBSCAN with the haversine metric, eps = 300 m, min_samples = 5. Points that belong to no
    cluster are noise and are counted, not dropped silently.

Only incidents whose status is 'closed' (completed) are used, so incidents still open when a
run ended are excluded. Output: data/hotspots.geojson with coordinates as [lon, lat] (GeoJSON
order) and data/hotspots_summary.json.

Caveat: the input is Ryan's simulation output (his incident generator on the Bengaluru road graph),
not recorded emergency calls. Hotspots show where the simulated demand falls, not real demand.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
from sklearn.cluster import DBSCAN, KMeans

BACKEND = Path(__file__).resolve().parents[2]
INCIDENTS_CSV = BACKEND / "data" / "real_engine" / "hotspot_incidents.csv"
OUT_GEOJSON = BACKEND / "data" / "hotspots.geojson"
OUT_SUMMARY = BACKEND / "data" / "hotspots_summary.json"
EARTH_RADIUS_M = 6_371_000.0
DBSCAN_EPS_M = 300.0
DBSCAN_MIN_SAMPLES = 5
K_RANGE = range(1, 11)
MIN_POINTS = 10


def load_completed_incidents(path: Path = INCIDENTS_CSV) -> np.ndarray:
    """Array of (lat, lon) for completed incidents. Empty array if the file has none."""
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; run scripts/run_headless.py dataset first")
    pts = []
    seen = set()
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if r.get("status") != "closed":
                continue
            try:
                lat, lon = float(r["lat"]), float(r["lon"])
            except (KeyError, ValueError):
                continue
            # The same incident appears once per strategy (streams are identical per seed and block).
            # Count it once, or density is doubled. The block and the rate are part of the key:
            # different start hours, day types and rates are different incident streams.
            key = (r["seed"], r.get("rate_per_hour", ""), r.get("start_hour", ""), r.get("day_type", ""),
                   r["incident_id"], lat, lon)
            if key in seen:
                continue
            seen.add(key)
            if math.isfinite(lat) and math.isfinite(lon):
                pts.append((lat, lon))
    return np.asarray(pts, dtype=float).reshape(-1, 2)


def to_metres(latlon: np.ndarray) -> np.ndarray:
    """Local equirectangular projection to metres: good enough for a city-sized area."""
    lat0 = float(np.mean(latlon[:, 0]))
    y = latlon[:, 0] * 110_574.0
    x = latlon[:, 1] * 111_320.0 * math.cos(math.radians(lat0))
    return np.column_stack([x, y])


def elbow_k(inertias: list[float]) -> int:
    """Index of the elbow: the point furthest from the line joining the first and last points."""
    n = len(inertias)
    if n <= 2:
        return 1
    x = np.arange(n, dtype=float)
    y = np.asarray(inertias, dtype=float)
    p1, p2 = np.array([x[0], y[0]]), np.array([x[-1], y[-1]])
    line = p2 - p1
    norm = np.linalg.norm(line)
    if norm == 0:
        return 1
    dists = []
    for xi, yi in zip(x, y):
        v = np.array([xi, yi]) - p1
        dists.append(abs(line[0] * v[1] - line[1] * v[0]) / norm)
    return int(K_RANGE[int(np.argmax(dists))])


def kmeans_hotspots(latlon: np.ndarray) -> tuple[int, list[dict], list[float]]:
    xy = to_metres(latlon)
    k_max = min(max(K_RANGE), len(xy))
    inertias = []
    for k in range(1, k_max + 1):
        km = KMeans(n_clusters=k, n_init=10, random_state=1).fit(xy)
        inertias.append(float(km.inertia_))
    k = min(elbow_k(inertias), k_max)
    km = KMeans(n_clusters=k, n_init=10, random_state=1).fit(xy)
    clusters = []
    for c in range(k):
        members = latlon[km.labels_ == c]
        clusters.append({"lat": float(members[:, 0].mean()), "lon": float(members[:, 1].mean()),
                         "n_incidents": int(len(members))})
    return k, clusters, inertias


def dbscan_hotspots(latlon: np.ndarray) -> tuple[list[dict], int]:
    rad = np.radians(latlon)
    eps = DBSCAN_EPS_M / EARTH_RADIUS_M
    labels = DBSCAN(eps=eps, min_samples=DBSCAN_MIN_SAMPLES, metric="haversine").fit(rad).labels_
    clusters = []
    for c in sorted(set(labels) - {-1}):
        members = latlon[labels == c]
        clusters.append({"lat": float(members[:, 0].mean()), "lon": float(members[:, 1].mean()),
                         "n_incidents": int(len(members))})
    return clusters, int(np.sum(labels == -1))


def build_geojson(kmeans: list[dict], dbscan: list[dict],
                  data_source: str = "synthetic-fake-engine") -> dict:
    features = []
    for method, clusters in (("kmeans", kmeans), ("dbscan", dbscan)):
        for i, c in enumerate(clusters, start=1):
            features.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [round(c["lon"], 6), round(c["lat"], 6)]},
                "properties": {"method": method, "cluster_id": i, "n_incidents": c["n_incidents"],
                               "data_source": data_source},
            })
    return {"type": "FeatureCollection", "features": features}


def run(incidents_csv: Path = INCIDENTS_CSV, out_geojson: Path | None = None,
        out_summary: Path | None = None, data_source: str = "ryan-engine-db") -> dict:
    # Resolved at call time so tests and callers can redirect the module-level output paths.
    out_geojson = OUT_GEOJSON if out_geojson is None else out_geojson
    out_summary = OUT_SUMMARY if out_summary is None else out_summary
    latlon = load_completed_incidents(incidents_csv)
    if len(latlon) < MIN_POINTS:
        summary = {"status": "skipped", "reason": f"only {len(latlon)} completed incidents; need {MIN_POINTS}",
                   "data_source": data_source}
        out_geojson.parent.mkdir(parents=True, exist_ok=True)
        out_geojson.write_text(json.dumps({"type": "FeatureCollection", "features": []}), encoding="utf-8")
        out_summary.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        return summary
    k, km_clusters, inertias = kmeans_hotspots(latlon)
    db_clusters, n_noise = dbscan_hotspots(latlon)
    summary = {
        "status": "ok", "data_source": data_source,
        "completed_incidents": int(len(latlon)),
        "kmeans": {"k_elbow": k, "inertia_by_k": inertias, "clusters": km_clusters},
        "dbscan": {"eps_m": DBSCAN_EPS_M, "min_samples": DBSCAN_MIN_SAMPLES,
                   "n_clusters": len(db_clusters), "n_noise": n_noise, "clusters": db_clusters},
    }
    out_geojson.parent.mkdir(parents=True, exist_ok=True)
    out_geojson.write_text(json.dumps(build_geojson(km_clusters, db_clusters, data_source), indent=2),
                           encoding="utf-8")
    out_summary.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    s = run()
    if s["status"] != "ok":
        print("skipped:", s["reason"])
        return 0
    print(f"completed incidents={s['completed_incidents']} kmeans_k={s['kmeans']['k_elbow']} "
          f"dbscan_clusters={s['dbscan']['n_clusters']} noise={s['dbscan']['n_noise']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
