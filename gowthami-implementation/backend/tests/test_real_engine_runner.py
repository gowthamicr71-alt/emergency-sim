"""The real-engine runner: Ryan's SimulationEngine, logged for the ETA model.

Needs RYAN_REPO (the folder with Ryan's sim/ and core/) and osmnx; skipped otherwise.
Uses the cached map under MAP_CACHE (default: CAPSTONE-PROJECT/maps-cache/city); skipped if it is missing.
"""
import os
from pathlib import Path

import pytest

from app.integration import ryan_runner as R

RYAN_REPO = os.environ.get("RYAN_REPO", "").strip()
needs_ryan = pytest.mark.skipif(
    not RYAN_REPO or not os.path.exists(os.path.join(RYAN_REPO, "sim", "engine.py")),
    reason="set RYAN_REPO to the folder that contains Ryan's sim/ and core/",
)
CACHE = Path(os.environ.get("MAP_CACHE", str(R.DEFAULT_MAP_CACHE)))
# Tests never download the map: without the cached graph they skip (Ryan's loader would fetch it
# from OpenStreetMap otherwise). Build the cache once with scripts/run_real_engine.py.
needs_map = pytest.mark.skipif(
    not (CACHE / "cache" / "graph.graphml").exists(),
    reason="no cached road graph under MAP_CACHE (tests do not download the map)",
)


def test_missing_ryan_repo_is_a_clear_error(tmp_path):
    with pytest.raises(R.RyanRepoError, match="RYAN_REPO"):
        R.import_ryan(tmp_path)


@pytest.fixture(scope="module")
def ryan_graph():
    ryan = R.import_ryan(RYAN_REPO)
    return ryan, R.load_graph(ryan, CACHE)


@needs_ryan
@needs_map
def test_stations_csv_becomes_ryans_fleet(ryan_graph):
    ryan, graph = ryan_graph
    engine, recorder, logger = R.build_engine(ryan, graph, seed=1, strategy="smart", rate_per_hour=6)
    snap = engine.snapshot()
    from app.sim.fleet import read_station_rows
    expected_units = sum(r["units"] for r in read_station_rows(R.DEFAULT_STATIONS_CSV))
    assert len(snap.units) == expected_units


@needs_ryan
@needs_map
def test_dispatch_rows_have_unit_type_features_and_actual_eta(ryan_graph):
    ryan, graph = ryan_graph
    engine, recorder, logger = R.build_engine(ryan, graph, seed=2, strategy="smart", rate_per_hour=6)
    info = R.run_horizon(engine, 3 * 3600)
    rows = recorder.finished_rows()
    assert rows and len(rows) == info["arrived"]
    assert info["drained"] is True
    for row in rows:
        assert row["unit_type"] in {"ambulance", "fire_engine", "patrol_car"}
        assert row["actual_eta_s"] == pytest.approx(row["arrived_at"] - row["assigned_at"])
        assert row["astar_eta_s"] > 0 and row["route_km"] > 0
        # Ryan's estimate is A* time times the emergency speed factor, so it is the baseline.
        assert row["baseline_eta_s"] == pytest.approx(row["planned_drive_s"])
    assert logger.fallbacks == 0
    assert not logger.candidates, "candidate features must be consumed or dropped at dispatch"


@needs_ryan
@needs_map
def test_naive_runs_log_trips_without_ml_features_from_the_hook(ryan_graph):
    ryan, graph = ryan_graph
    engine, recorder, logger = R.build_engine(ryan, graph, seed=3, strategy="naive", rate_per_hour=6)
    R.run_horizon(engine, 2 * 3600)
    rows = recorder.finished_rows()
    assert rows and all(row["strategy"] == "naive" for row in rows)
    # The hook only runs for smart dispatch, so naive rows have no logged features.
    assert all(row["astar_eta_s"] is None for row in rows)


@needs_ryan
@needs_map
def test_same_seed_gives_the_same_trips(ryan_graph):
    ryan, graph = ryan_graph

    def trips(seed):
        engine, recorder, _ = R.build_engine(ryan, graph, seed=seed, strategy="smart", rate_per_hour=6)
        R.run_horizon(engine, 2 * 3600)
        return [(r["incident_id"], r["unit_id"], round(r["actual_eta_s"], 6))
                for r in recorder.finished_rows()]

    assert trips(4) == trips(4)
