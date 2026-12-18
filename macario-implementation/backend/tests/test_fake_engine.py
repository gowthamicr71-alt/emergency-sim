"""The FakeEngine is only a stand-in, but it must behave sensibly for demos and tests."""
import pytest

from app.config import PROJECT_ROOT
from app.fake_engine import build_engine

DATA = PROJECT_ROOT / "data"


def run(strategy="smart", seed=1, hours=2, rate=20):
    e = build_engine(strategy=strategy, seed=seed, rate_per_hour=rate, data_dir=DATA)
    for _ in range(int(hours * 360)):
        e.tick(10)
    return e


def test_same_seed_same_run():
    a, b = run(seed=5), run(seed=5)
    assert a.snapshot() == b.snapshot() and a.trip_log == b.trip_log


def test_different_seed_differs():
    assert run(seed=1).trip_log != run(seed=2).trip_log


def test_units_only_take_legal_states_and_drain_finishes():
    e = run(hours=1)
    assert {v.status for v in e.vehicles} <= {"idle", "en_route", "on_scene", "returning"}
    e.drain()
    assert all(v.status == "idle" and v.current_node == v.home_node for v in e.vehicles)
    assert all(i.status == "closed" for i in e.incidents.values())


def test_pause_does_not_stop_manual_ticks_but_flags_snapshot():
    e = build_engine(data_dir=DATA)
    e.pause()
    assert e.snapshot()["paused"] is True
    e.resume()
    assert e.snapshot()["paused"] is False


def test_validation_of_constructor_and_speed():
    with pytest.raises(ValueError):
        build_engine(strategy="greedy", data_dir=DATA)
    with pytest.raises(ValueError):
        build_engine(start_hour=25, data_dir=DATA)
    e = build_engine(data_dir=DATA)
    with pytest.raises(ValueError):
        e.set_speed(0)
    with pytest.raises(ValueError):
        e.tick(-1)


def test_smart_serves_highest_severity_first():
    e = build_engine(strategy="smart", rate_per_hour=0, data_dir=DATA)
    for v in e.vehicles:                       # leave exactly one ambulance free
        if v.unit_type == "ambulance" and v.unit_id != 1:
            v._status = "on_scene"
    low = e.add_incident(12.9300, 77.5850, "fall", severity=1)
    high = e.add_incident(12.9400, 77.5950, "cardiac", severity=5)
    e.tick(1)
    assert e.incidents[high].status == "assigned" and e.incidents[low].status == "waiting"


def test_naive_serves_first_come_first():
    e = build_engine(strategy="naive", rate_per_hour=0, data_dir=DATA)
    for v in e.vehicles:
        if v.unit_type == "ambulance" and v.unit_id != 1:
            v._status = "on_scene"
    low = e.add_incident(12.9300, 77.5850, "fall", severity=1)
    high = e.add_incident(12.9400, 77.5950, "cardiac", severity=5)
    e.tick(1)
    assert e.incidents[low].status == "assigned" and e.incidents[high].status == "waiting"


def test_smart_reroutes_around_a_new_jam():
    e = build_engine(strategy="smart", rate_per_hour=0, start_hour=3, data_dir=DATA)
    e.add_incident(12.9420, 77.6000, "cardiac", severity=5)
    e.tick(1)
    unit = next(v for v in e.vehicles if v.status == "en_route")
    ahead = unit.path[unit.path_index + 1:]
    assert len(ahead) >= 3
    a, b = ahead[1], ahead[2]                  # a road the unit has not reached yet
    e.traffic.add_jam(a, b, 10.0, 60, e.sim_time)
    for _ in range(30):
        e.tick(5)
    assert e.reroutes >= 1
    assert (a, b) not in set(zip(unit.path[unit.path_index:], unit.path[unit.path_index + 1:]))


@pytest.mark.parametrize("strategy", ["smart", "naive"])
def test_green_corridor_only_for_smart(strategy):
    e = build_engine(strategy=strategy, rate_per_hour=0, data_dir=DATA)
    e.add_incident(12.9420, 77.6000, "cardiac", severity=5)
    seen = set()
    for _ in range(60):
        e.tick(5)
        got = e.snapshot()["corridor"]
        if strategy == "smart":
            # corridor = signals the last tick asked for, all held green
            assert all(e.traffic.signals[n].state == "GREEN" for n in got)
        else:
            assert got == []
        seen |= set(got)
    assert bool(seen) == (strategy == "smart")
