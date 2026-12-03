"""Tests for sim/generator.py: determinism and statistics."""

import itertools
import math
from collections import Counter
from dataclasses import replace
from typing import Any

import numpy as np
import pytest

from core.incident import Incident, IncidentType
from sim.generator import GeneratorConfig, IncidentGenerator
from sim.traffic import SECONDS_PER_DAY, SECONDS_PER_HOUR
from tests.fixtures.graphs import diamond, random_city

ALL_DAY: tuple[tuple[float, float], ...] = ()  # no rush hours: a constant rate
ONLY_MEDICAL = {
    IncidentType.MEDICAL: 1.0,
    IncidentType.TRAFFIC_ACCIDENT: 0.0,
    IncidentType.FIRE: 0.0,
    IncidentType.CRIME: 0.0,
}


def generator(seed: int = 42, **config_changes: Any) -> IncidentGenerator:
    config = replace(GeneratorConfig(), **config_changes)
    return IncidentGenerator(random_city().to_road_graph(), seed, config)


def fingerprint(incidents: list[Incident]) -> list[tuple[Any, ...]]:
    """Every field that a run depends on."""
    return [(i.id, i.type, i.severity, i.node_id, i.lat, i.lon, i.reported_at) for i in incidents]


# ------------------------------------------------------------ determinism


def test_same_seed_gives_an_identical_stream() -> None:
    first = generator(seed=42).generate_until(SECONDS_PER_DAY)
    second = generator(seed=42).generate_until(SECONDS_PER_DAY)
    assert len(first) > 50
    assert fingerprint(first) == fingerprint(second)


def test_different_seed_gives_a_different_stream() -> None:
    first = generator(seed=42).generate_until(SECONDS_PER_DAY)
    other = generator(seed=43).generate_until(SECONDS_PER_DAY)
    assert fingerprint(first) != fingerprint(other)


def test_stream_does_not_depend_on_the_tick_length() -> None:
    in_one_go = generator().generate_until(SECONDS_PER_DAY)
    by_ticks = generator()
    in_ticks = [i for t in range(15, 86_401, 15) for i in by_ticks.generate_until(float(t))]
    assert fingerprint(in_ticks) == fingerprint(in_one_go)


def test_drawing_service_times_does_not_change_the_incidents() -> None:
    plain = generator().generate_until(SECONDS_PER_DAY)
    busy = generator()
    mixed = []
    for t in range(600, 86_401, 600):
        for incident in busy.generate_until(float(t)):
            busy.service_time_s(incident)
            mixed.append(incident)
    assert fingerprint(mixed) == fingerprint(plain)


def test_same_seed_gives_the_same_service_times() -> None:
    incidents = generator().generate_until(SECONDS_PER_DAY)
    first, second = generator(), generator()
    assert [first.service_time_s(i) for i in incidents] == [
        second.service_time_s(i) for i in incidents
    ]


# ------------------------------------------------------------ the incidents


def test_incidents_are_valid_and_in_time_order() -> None:
    graph = random_city().to_road_graph()
    incidents = IncidentGenerator(graph, 1).generate_until(SECONDS_PER_DAY)
    times = [i.reported_at for i in incidents]
    assert times == sorted(times)
    assert all(0.0 < t < SECONDS_PER_DAY for t in times)
    for incident in incidents:
        assert (incident.lat, incident.lon) == graph.position(incident.node_id)


def test_ids_count_up_from_one_by_default() -> None:
    incidents = generator().generate_until(6 * SECONDS_PER_HOUR)
    assert [i.id for i in incidents] == list(range(1, len(incidents) + 1))


def test_ids_can_come_from_a_shared_counter() -> None:
    counter = itertools.count(100)
    graph = random_city().to_road_graph()
    incidents = IncidentGenerator(graph, 1, next_id=lambda: next(counter)).generate_until(
        6 * SECONDS_PER_HOUR
    )
    assert incidents[0].id == 100
    assert [i.id for i in incidents] == list(range(100, 100 + len(incidents)))


def test_each_incident_is_returned_once() -> None:
    gen = generator()
    first = gen.generate_until(SECONDS_PER_DAY / 2)
    second = gen.generate_until(SECONDS_PER_DAY)
    assert first and second
    assert first[-1].reported_at < SECONDS_PER_DAY / 2 <= second[0].reported_at


def test_time_cannot_go_backwards() -> None:
    gen = generator()
    gen.generate_until(100.0)
    with pytest.raises(ValueError, match="backwards"):
        gen.generate_until(99.0)


# ------------------------------------------------------------ statistics


def test_arrival_count_matches_the_rate() -> None:
    """12 per hour for 2,000 hours: mean 24,000, standard deviation about 155."""
    incidents = generator(base_rate_per_hour=12.0, peak_hours=ALL_DAY).generate_until(
        2000 * SECONDS_PER_HOUR
    )
    assert abs(len(incidents) - 24_000) <= 4 * 155


def test_gaps_between_arrivals_look_exponential() -> None:
    """For an exponential distribution the mean equals the standard deviation."""
    incidents = generator(base_rate_per_hour=12.0, peak_hours=ALL_DAY).generate_until(
        2000 * SECONDS_PER_HOUR
    )
    gaps = np.diff([0.0] + [i.reported_at for i in incidents])
    assert gaps.mean() == pytest.approx(300.0, rel=0.03)  # 3600 s / 12
    assert gaps.std() / gaps.mean() == pytest.approx(1.0, abs=0.03)
    # P(gap > mean) = e^-1 = 0.368 for an exponential distribution.
    assert (gaps > 300.0).mean() == pytest.approx(math.exp(-1), abs=0.01)


def test_rush_hours_have_more_incidents() -> None:
    """Base 4/h, peak 12/h: 5 peak hours and 19 normal hours a day, for 200 days."""
    incidents = generator(base_rate_per_hour=4.0, peak_rate_per_hour=12.0).generate_until(
        200 * SECONDS_PER_DAY
    )
    in_peak = sum(1 for i in incidents if in_rush_hour(i.reported_at))
    assert abs(in_peak - 200 * 5 * 12) <= 4 * math.sqrt(12_000)
    assert abs((len(incidents) - in_peak) - 200 * 19 * 4) <= 4 * math.sqrt(15_200)


def in_rush_hour(time_s: float) -> bool:
    """08:00-10:00 or 17:00-20:00, written out by hand (not using the code under test)."""
    hour = (time_s % SECONDS_PER_DAY) / SECONDS_PER_HOUR
    return 8.0 <= hour < 10.0 or 17.0 <= hour < 20.0


def test_types_and_severities_follow_the_tables() -> None:
    config = GeneratorConfig()
    incidents = generator(base_rate_per_hour=60.0, peak_hours=ALL_DAY).generate_until(
        500 * SECONDS_PER_HOUR
    )
    n = len(incidents)
    types = Counter(i.type for i in incidents)
    for kind, probability in config.type_probabilities.items():
        assert types[kind] / n == pytest.approx(probability, abs=0.015)
    medical = [i.severity for i in incidents if i.type is IncidentType.MEDICAL]
    severities = Counter(medical)
    table = config.severity_probabilities[IncidentType.MEDICAL]
    for severity, probability in zip(range(1, 6), table, strict=True):
        assert severities[severity] / len(medical) == pytest.approx(probability, abs=0.015)


def test_custom_tables_are_used() -> None:
    incidents = generator(
        type_probabilities=ONLY_MEDICAL,
        severity_probabilities={
            **GeneratorConfig().severity_probabilities,
            IncidentType.MEDICAL: (0.0, 0.0, 0.0, 0.0, 1.0),
        },
    ).generate_until(SECONDS_PER_DAY)
    assert {(i.type, i.severity) for i in incidents} == {(IncidentType.MEDICAL, 5)}


def test_locations_follow_the_node_weights() -> None:
    graph = diamond().to_road_graph()
    gen = IncidentGenerator(
        graph,
        7,
        GeneratorConfig(base_rate_per_hour=60.0, peak_hours=ALL_DAY),
        node_weights={1: 3.0, 4: 1.0},
    )
    nodes = Counter(i.node_id for i in gen.generate_until(200 * SECONDS_PER_HOUR))
    assert set(nodes) == {1, 4}
    assert nodes[1] / (nodes[1] + nodes[4]) == pytest.approx(0.75, abs=0.02)


def test_service_time_has_the_configured_mean_for_each_type() -> None:
    gen = generator()
    config = GeneratorConfig()
    for kind in IncidentType:
        incident = Incident(
            id=1, type=kind, severity=3, node_id=1, lat=12.9, lon=77.5, reported_at=0.0
        )
        samples = np.array([gen.service_time_s(incident) for _ in range(20_000)])
        assert (samples > 0).all()
        expected = config.mean_service_minutes[kind] * 60.0
        assert samples.mean() == pytest.approx(expected, rel=0.03)


# ------------------------------------------------------------ bad settings


@pytest.mark.parametrize(
    "changes",
    [
        {"base_rate_per_hour": -1.0},
        {"base_rate_per_hour": math.nan},
        {"peak_rate_per_hour": math.inf},
        {"base_rate_per_hour": 0.0, "peak_rate_per_hour": 0.0},
        {"peak_hours": ((9.0, 8.0),)},
        {"type_probabilities": {**ONLY_MEDICAL, IncidentType.MEDICAL: 0.9}},
        {"type_probabilities": {**ONLY_MEDICAL, IncidentType.FIRE: -0.1}},
        {"type_probabilities": {IncidentType.MEDICAL: 1.0}},
        {"severity_probabilities": {IncidentType.MEDICAL: (1.0, 0.0, 0.0, 0.0, 0.0)}},
        {
            "severity_probabilities": {
                **GeneratorConfig().severity_probabilities,
                IncidentType.FIRE: (0.5, 0.5),
            }
        },
        {
            "severity_probabilities": {
                **GeneratorConfig().severity_probabilities,
                IncidentType.FIRE: (0.5, 0.5, 0.5, 0.0, 0.0),
            }
        },
        {"mean_service_minutes": {**GeneratorConfig().mean_service_minutes, IncidentType.FIRE: 0}},
        {"mean_service_minutes": {IncidentType.FIRE: 30.0}},
    ],
)
def test_bad_config_is_rejected(changes: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        replace(GeneratorConfig(), **changes)


@pytest.mark.parametrize(
    "weights",
    [{}, {1: 0.0}, {1: -1.0, 2: 2.0}, {99: 1.0}, {1: math.nan}, {1: math.inf}],
)
def test_bad_node_weights_are_rejected(weights: dict[int, float]) -> None:
    with pytest.raises(ValueError, match="weight"):
        IncidentGenerator(diamond().to_road_graph(), 1, node_weights=weights)
