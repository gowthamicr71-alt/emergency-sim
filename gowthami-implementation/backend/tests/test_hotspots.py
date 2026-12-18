# backend/tests/test_hotspots.py   (owner: Gowthami)
"""Hotspot helpers: elbow choice, projection, DBSCAN on a known layout, GeoJSON order."""
import csv
import json

import numpy as np

from app.ml import hotspots as H


def test_elbow_picks_the_bend():
    # Inertia drops sharply until k=3, then flattens: the elbow is at k=3 (index 2 -> K_RANGE[2]).
    inertias = [1000.0, 400.0, 50.0, 45.0, 40.0, 36.0]
    assert H.elbow_k(inertias) == 3


def test_elbow_with_one_point_defaults_to_one():
    assert H.elbow_k([10.0]) == 1


def test_to_metres_gives_roughly_correct_distance():
    # 0.001 degrees of latitude is about 111 m
    pts = np.array([[51.0, -0.1], [51.001, -0.1]])
    xy = H.to_metres(pts)
    assert abs((xy[1, 1] - xy[0, 1]) - 111.0) < 2.0


def test_dbscan_finds_two_dense_clusters_and_noise(tmp_path):
    rng = np.random.default_rng(3)
    base_a, base_b = (51.50, -0.12), (51.52, -0.08)
    # 40 m spread around two centres: far inside the 300 m eps
    a = np.column_stack([base_a[0] + rng.normal(scale=0.0004, size=20),
                         base_a[1] + rng.normal(scale=0.0004, size=20)])
    b = np.column_stack([base_b[0] + rng.normal(scale=0.0004, size=20),
                         base_b[1] + rng.normal(scale=0.0004, size=20)])
    noise = np.array([[51.60, -0.30]])
    latlon = np.vstack([a, b, noise])
    clusters, n_noise = H.dbscan_hotspots(latlon)
    assert len(clusters) == 2
    assert n_noise == 1
    assert sorted(c["n_incidents"] for c in clusters) == [20, 20]


def test_geojson_uses_lon_lat_order():
    gj = H.build_geojson([{"lat": 51.5, "lon": -0.1, "n_incidents": 7}], [])
    assert gj["features"][0]["geometry"]["coordinates"] == [-0.1, 51.5]
    assert gj["features"][0]["geometry"]["type"] == "Point"


def test_run_skips_with_too_few_points(tmp_path, monkeypatch):
    csv_path = tmp_path / "incidents.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["seed", "incident_id", "status", "lat", "lon"])
        w.writeheader()
        w.writerow({"seed": 1, "incident_id": 1, "status": "closed", "lat": 51.5, "lon": -0.1})
    monkeypatch.setattr(H, "OUT_GEOJSON", tmp_path / "hotspots.geojson")
    monkeypatch.setattr(H, "OUT_SUMMARY", tmp_path / "summary.json")
    s = H.run(csv_path)
    assert s["status"] == "skipped"
    assert json.loads((tmp_path / "hotspots.geojson").read_text())["features"] == []


def test_open_incidents_are_excluded(tmp_path):
    csv_path = tmp_path / "incidents.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["seed", "incident_id", "status", "lat", "lon"])
        w.writeheader()
        w.writerow({"seed": 1, "incident_id": 1, "status": "closed", "lat": 51.5, "lon": -0.1})
        w.writerow({"seed": 1, "incident_id": 2, "status": "waiting", "lat": 51.6, "lon": -0.2})
    pts = H.load_completed_incidents(csv_path)
    assert len(pts) == 1


def test_same_incident_under_two_strategies_counted_once(tmp_path):
    csv_path = tmp_path / "incidents.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["strategy", "seed", "incident_id", "status", "lat", "lon"])
        w.writeheader()
        for strat in ("naive", "smart"):
            w.writerow({"strategy": strat, "seed": 1, "incident_id": 7, "status": "closed",
                        "lat": 51.5, "lon": -0.1})
    assert len(H.load_completed_incidents(csv_path)) == 1
