"""Congestion, jams and the RED -> GREEN -> AMBER signal state machine."""
import random

import pytest

from app.fake_engine import SyntheticRoadGraph
from app.sim.entities import Ambulance
from app.sim.traffic import RED_PENALTY_S, Signal, TrafficModel, bump, corridor_nodes

H = 3600.0


@pytest.fixture
def graph():
    return SyntheticRoadGraph(6, 6)


def model(graph, seed=1, day_type="weekday", **kw):
    kw.setdefault("jams_per_hour", 0)          # no random jams unless a test wants them
    return TrafficModel(graph, seed=seed, day_type=day_type, **kw)


# ---------------------------------------------------------------- rush hour
def test_bump_shape():
    assert bump(9.0, 9.0, 4) == pytest.approx(1.0)
    assert bump(10.0, 9.0, 4) == pytest.approx(0.7071, abs=1e-4)
    assert bump(11.0, 9.0, 4) == 0.0
    assert bump(3.0, 9.0, 4) == 0.0


def test_rush_peaks_at_0900_and_1830(graph):
    tm = model(graph)
    assert tm.rush(9 * H) == pytest.approx(1.0)
    assert tm.rush(18.5 * H) == pytest.approx(1.2)
    assert tm.rush(13 * H) == 0.0 and tm.rush(3 * H) == 0.0
    assert tm.rush(8 * H) < tm.rush(9 * H) > tm.rush(10 * H)
    assert tm.rush((24 + 9) * H) == pytest.approx(1.0)     # same every day


def test_congestion_is_always_at_least_one(graph):
    tm = model(graph, jams_per_hour=30)
    for t in range(0, 48 * 3600, 900):
        tm.update(float(t))
        assert all(tm.congestion(u, v, t) >= 1.0 for u, v in tm.edges)


def test_weekend_is_half_strength(graph):
    wd, we = model(graph, day_type="weekday"), model(graph, day_type="weekend")
    wd.update(9 * H)
    we.update(9 * H)
    for e in wd.edges:
        assert (we.factor[e] - 1) == pytest.approx((wd.factor[e] - 1) / 2)


def test_invalid_day_type(graph):
    with pytest.raises(ValueError):
        TrafficModel(graph, seed=1, day_type="holiday")


def test_same_seed_same_traffic_and_no_global_random(graph):
    state = random.getstate()
    a, b = model(graph, seed=7, jams_per_hour=20), model(graph, seed=7, jams_per_hour=20)
    for t in range(0, 6 * 3600, 60):
        assert a.update(float(t)) == b.update(float(t))
    assert a.factor == b.factor and a.jams == b.jams
    assert a.signal_states() == b.signal_states()
    assert random.getstate() == state


def test_different_seed_differs(graph):
    a, b = model(graph, seed=1), model(graph, seed=2)
    a.update(9 * H)
    b.update(9 * H)
    assert a.factor != b.factor


def test_time_cannot_go_backwards(graph):
    tm = model(graph)
    tm.update(100.0)
    with pytest.raises(ValueError):
        tm.update(50.0)


# ---------------------------------------------------------------- jams
def test_jam_reported_as_changed_then_expires(graph):
    tm = model(graph)
    tm.update(3 * H)                           # night: free flow
    tm.add_jam(0, 1, factor=4.0, minutes=10, t=3 * H)
    changed = tm.update(3 * H + 1)
    assert (0, 1) in changed and (1, 0) not in changed
    assert tm.congestion(0, 1, 3 * H + 1) == 4.0
    assert (0, 1, 4.0) in tm.congested_edges(2.0)
    changed = tm.update(3 * H + 601)           # 10 minutes later
    assert (0, 1) in changed
    assert tm.congestion(0, 1, 3 * H + 601) == 1.0
    assert (0, 1) not in tm.jams


def test_small_change_is_not_reported(graph):
    tm = model(graph)
    tm.update(3 * H)
    tm.add_jam(0, 1, factor=1.1, minutes=5, t=3 * H)
    assert (0, 1) not in tm.update(3 * H + 1)  # 10 % < 20 % threshold


@pytest.mark.parametrize("u,v,factor,minutes", [
    (0, 35, 4.0, 10),          # not a road
    (0, 1, 0.5, 10),           # factor below 1
    (0, 1, 50.0, 10),          # factor too big
    (0, 1, 4.0, 0),            # no duration
    (0, 1, 4.0, -5),
    (0, 1, 4.0, 10_000),       # too long
])
def test_add_jam_validation(graph, u, v, factor, minutes):
    with pytest.raises(ValueError):
        model(graph).add_jam(u, v, factor, minutes, 0.0)


def test_random_jams_appear_when_rate_is_positive(graph):
    tm = model(graph, jams_per_hour=60)
    for t in range(0, 3600, 30):
        tm.update(float(t))
    assert tm.jams or tm.congested_edges(3.0)


# ---------------------------------------------------------------- signals
def test_signal_cycle_timings():
    s = Signal(1)
    seen = [s.state]
    for _ in range(65):
        s.step(1.0)
        seen.append(s.state)
    assert seen[:30] == ["RED"] * 30
    assert seen[30:60] == ["GREEN"] * 30
    assert seen[60:65] == ["AMBER"] * 5
    assert seen[65] == "RED"


def test_signal_offset_and_large_step():
    assert Signal(1, offset=31).state == "GREEN"
    assert Signal(1, offset=62).state == "AMBER"
    s = Signal(1)
    s.step(65 * 3 + 31)                         # three full cycles plus 31 s
    assert s.state == "GREEN"
    with pytest.raises(ValueError):
        Signal(1, offset=-1)
    with pytest.raises(ValueError):
        s.step(-1)


def test_override_holds_green_and_release_resumes_cycle():
    s = Signal(1)
    s.set_override(True)
    for _ in range(200):
        s.step(1.0)
        assert s.state == "GREEN"
    s.set_override(False)
    s.step(29.0)
    assert s.state == "GREEN"
    s.step(1.0)
    assert s.state == "AMBER"
    s.step(5.0)
    assert s.state == "RED"


def test_signals_only_at_major_junctions_and_deterministic(graph):
    tm = model(graph, n_signals=10)
    assert len(tm.signals) == 10
    assert all(len(graph.adj[n]) >= 3 for n in tm.signals)
    assert sorted(tm.signals) == sorted(model(graph, n_signals=10).signals)


def test_signal_penalty_and_preempt(graph):
    tm = model(graph)
    node = next(iter(tm.signals))
    no_signal = next(n for n in graph.adj if n not in tm.signals)
    assert tm.signal_penalty(no_signal, 0) == 0.0
    tm.preempt([node])
    assert tm.signals[node].state == "GREEN" and tm.signal_penalty(node, 0) == 0.0
    others = [s for n, s in tm.signals.items() if n != node]
    assert not any(s.override for s in others)
    tm.preempt([])                             # released: cycles again
    assert not tm.signals[node].override
    tm.update(0.0)
    tm.update(31.0)
    assert tm.signals[node].state == "AMBER"
    tm.update(36.0)
    assert tm.signal_penalty(node, 36.0) == RED_PENALTY_S


def test_corridor_covers_only_signals_within_300m_ahead(graph):
    tm = model(graph, n_signals=100)           # every major junction has a signal
    v = Ambulance(1, 0)
    path = [0, 1, 2, 3, 4, 5]                  # along the bottom row, ~217 m per road
    v.assign(9, path)
    nodes = corridor_nodes(graph, [v], tm.signals, radius_m=300)
    assert nodes == [n for n in [1] if n in tm.signals]
    idle = Ambulance(2, 0)
    assert corridor_nodes(graph, [idle], tm.signals) == []
