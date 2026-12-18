"""The snapshot the browser receives must match the team contract at every point of a run."""
import copy
import json

import pytest
from pydantic import ValidationError

from app.adapters.contracts import EngineContractError, check_engine
from app.config import PROJECT_ROOT
from app.fake_engine import build_engine
from app.sim.snapshot import REQUIRED_KEYS, validate_snapshot

DATA = PROJECT_ROOT / "data"
TRIP_FIELDS = {"route_km", "n_junctions", "hour", "is_weekend", "mean_congestion",
               "n_signals", "unit_type", "astar_eta_s", "actual_eta_s", "strategy", "seed"}


@pytest.fixture(scope="module")
def engine():
    return build_engine(strategy="smart", seed=3, rate_per_hour=30, data_dir=DATA)


def test_contract_keys_match_guide():
    assert set(REQUIRED_KEYS) == {"sim_time", "speed", "paused", "strategy", "stations",
                                  "units", "incidents", "routes", "congested", "signals", "kpis"}


def test_fake_engine_meets_engine_contract(engine):
    check_engine(engine)
    with pytest.raises(EngineContractError, match="tick"):
        check_engine(object())


def test_snapshot_valid_through_a_run(engine):
    validate_snapshot(engine.snapshot())
    for _ in range(6):
        engine.tick(600)
        snap = engine.snapshot()
        validate_snapshot(snap)
        json.dumps(snap)                       # must be JSON-serialisable
    assert engine.snapshot()["kpis"]["closed"] > 0
    engine.drain()
    snap = engine.snapshot()
    validate_snapshot(snap)
    assert snap["incidents"] == [] and snap["kpis"]["units_busy"] == 0


def test_snapshot_coordinates_are_lat_lon(engine):
    """Jayanagar is at about 12.9 N, 77.6 E: a swapped pair would fail this."""
    snap = engine.snapshot()
    points = [(x["lat"], x["lon"]) for k in ("stations", "units", "signals")
              for x in snap[k]]
    points += [tuple(c) for r in snap["routes"] + snap["congested"] for c in r["coords"]]
    assert points
    assert all(12.8 < lat < 13.1 and 77.4 < lon < 77.8 for lat, lon in points)


def test_trip_log_has_contract_fields(engine):
    assert engine.trip_log
    for trip in engine.trip_log:
        assert set(trip) == TRIP_FIELDS
        assert trip["actual_eta_s"] >= 0 and trip["unit_type"] in (
            "ambulance", "fire_engine", "patrol_car")


@pytest.mark.parametrize("mutate", [
    lambda s: s.pop("kpis"),
    lambda s: s.pop("routes"),
    lambda s: s["units"][0].update(status="parked"),
    lambda s: s["units"][0].update(type="tank"),
    lambda s: s["units"][0].update(lat=212.9),
    lambda s: s["signals"][0].update(state="BLUE"),
    lambda s: s["kpis"].update(closed=-1),
    lambda s: s.update(speed=0),
])
def test_validator_rejects_broken_snapshots(engine, mutate):
    snap = copy.deepcopy(engine.snapshot())
    mutate(snap)
    with pytest.raises(ValidationError):
        validate_snapshot(snap)


def test_extra_keys_are_allowed(engine):
    snap = copy.deepcopy(engine.snapshot())
    snap["something_new"] = [1, 2]
    validate_snapshot(snap)


@pytest.mark.parametrize("name", ["stations.geojson", "roads.geojson"])
def test_geojson_files_are_lon_lat(name):
    data = json.loads((DATA / name).read_text(encoding="utf-8"))
    assert data["type"] == "FeatureCollection" and data["features"]
    for f in data["features"]:
        geom = f["geometry"]
        coords = [geom["coordinates"]] if geom["type"] == "Point" else geom["coordinates"]
        for lon, lat in coords:
            assert 77.4 < lon < 77.8 and 12.8 < lat < 13.1


def test_stations_csv_matches_spec():
    import csv
    with open(DATA / "stations.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert list(rows[0]) == ["station_id", "name", "type", "lat", "lon", "units"]
    kinds = [r["type"] for r in rows]
    assert 3 <= kinds.count("hospital") <= 4
    assert kinds.count("fire") == 2
    assert 2 <= kinds.count("police") <= 3
    assert 15 <= sum(int(r["units"]) for r in rows) <= 20
    assert all("illustrative" in r["name"] for r in rows)
