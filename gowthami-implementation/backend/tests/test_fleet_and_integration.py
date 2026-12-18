# backend/tests/test_fleet_and_integration.py   (owner: Gowthami)
"""Fleet loading from data/stations.csv, and a short end-to-end simulation on the fake engine.

The fake engine stands in for Ryan's Engine. Integration with the real engine is NOT tested here
because that code is not in this repository yet (see docs/INTEGRATION.md when it exists).
"""
from app.fake_engine import FakeEngine
from app.sim.fleet import load_fleet_details


def test_fleet_loads_nine_stations_and_eighteen_units(graph):
    load = load_fleet_details(graph)
    assert len(load.stations) == 9
    assert len(load.vehicles) == 18
    assert sum(load.units_by_type().values()) == 18


def test_every_unit_has_a_station(graph):
    load = load_fleet_details(graph)
    assert set(load.station_of_unit) == {v.unit_id for v in load.vehicles}


def test_short_run_is_deterministic_and_consistent():
    def run():
        eng = FakeEngine(strategy="smart", seed=4, rate_per_hour=12.0, start_hour=8)
        end = eng.sim_time + 1800
        while eng.sim_time < end:
            eng.tick(1.0)
        eng.drain(dt=10.0, max_sim_s=6 * 3600)
        return eng

    a, b = run(), run()
    assert a.trip_log == b.trip_log                      # same seed, same outcome
    # every incident that was answered has an arrival at or after its report time
    for inc in a.incidents.values():
        if inc.arrived_at is not None:
            assert inc.arrived_at >= inc.reported_at
    # every completed trip has a non-negative actual ETA
    assert all(t["actual_eta_s"] >= 0 for t in a.trip_log)
    # nothing left in flight after drain
    assert all(v.status == "idle" for v in a.vehicles)
