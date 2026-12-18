# backend/tests/test_incidents.py   (owner: Gowthami)
"""Incident generator: specification, determinism, timing and service-time sanity."""
import numpy as np
import pytest

from app.sim.incidents import INCIDENT_SPECS, IncidentGenerator, draw_severity, service_time, spec_for


def test_probabilities_sum_to_one():
    assert sum(s.probability for s in INCIDENT_SPECS) == pytest.approx(1.0)


def test_specification_matches_brief():
    probs = {s.code: s.probability for s in INCIDENT_SPECS}
    assert probs["cardiac"] == pytest.approx(0.30)
    assert probs["accident"] == pytest.approx(0.35)
    assert probs["fire"] == pytest.approx(0.15)
    assert probs["crime"] == pytest.approx(0.20)
    means = {s.code: s.mean_service_s for s in INCIDENT_SPECS}
    assert means["cardiac"] == pytest.approx(20 * 60)
    assert means["accident"] == pytest.approx(25 * 60)
    assert means["fire"] == pytest.approx(40 * 60)
    assert means["crime"] == pytest.approx(15 * 60)


def test_generator_is_reproducible(graph):
    a = [i.reported_at for i in IncidentGenerator(graph, rate_per_hour=30, seed=7).due(3600)]
    b = [i.reported_at for i in IncidentGenerator(graph, rate_per_hour=30, seed=7).due(3600)]
    assert a == b and len(a) > 0


def test_due_does_not_repeat_incidents(graph):
    gen = IncidentGenerator(graph, rate_per_hour=30, seed=3)
    first = gen.due(1800)
    second = gen.due(1800)
    assert second == [] or all(i.reported_at > 1800 for i in second)
    assert all(i.reported_at <= 1800 for i in first)


def test_rate_is_roughly_respected(graph):
    counts = [len(IncidentGenerator(graph, rate_per_hour=60, seed=s).due(3600)) for s in range(1, 21)]
    assert 45 <= np.mean(counts) <= 75   # 60 per hour, loose band for 20 seeds


def test_service_time_mean_near_spec():
    rng = np.random.default_rng(5)
    draws = [service_time("cardiac", rng) for _ in range(4000)]
    assert np.mean(draws) == pytest.approx(20 * 60, rel=0.1)


def test_severity_stays_in_range():
    rng = np.random.default_rng(9)
    vals = [draw_severity(3, rng) for _ in range(500)]
    assert min(vals) >= 1 and max(vals) <= 5


def test_unknown_type_raises():
    with pytest.raises((KeyError, ValueError)):
        spec_for("not_a_type")
