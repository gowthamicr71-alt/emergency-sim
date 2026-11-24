"""Tests for core/incident.py."""

import heapq
import math
from typing import Any

import pytest

from core.exceptions import InvalidIncidentError
from core.incident import Incident, IncidentStatus, IncidentType, Station, StationKind


def make_incident(**changes: Any) -> Incident:
    """Build a valid incident, changing only the fields a test cares about."""
    fields: dict[str, Any] = {
        "id": 1,
        "type": IncidentType.MEDICAL,
        "severity": 3,
        "node_id": 10,
        "lat": 12.91,
        "lon": 77.48,
        "reported_at": 100.0,
    }
    fields.update(changes)
    return Incident(**fields)


def test_new_incident_starts_open() -> None:
    assert make_incident().status is IncidentStatus.OPEN


@pytest.mark.parametrize("severity", [1, 5])
def test_severity_limits_are_accepted(severity: int) -> None:
    assert make_incident(severity=severity).severity == severity


@pytest.mark.parametrize("location", [(-90.0, -180.0), (90.0, 180.0)])
def test_extreme_valid_coordinates_are_accepted(location: tuple[float, float]) -> None:
    incident = make_incident(lat=location[0], lon=location[1])
    assert (incident.lat, incident.lon) == location


@pytest.mark.parametrize(
    "bad_field",
    [
        {"id": 0},
        {"severity": 0},
        {"severity": 6},
        {"severity": 2.5},
        {"severity": True},
        {"lat": 90.1},
        {"lat": -90.1},
        {"lon": 180.1},
        {"lon": -180.1},
        {"lat": math.nan},
        {"lon": math.inf},
        {"reported_at": -1.0},
        {"reported_at": math.nan},
        {"reported_at": math.inf},
        {"type": "MEDICAL"},
    ],
)
def test_invalid_field_is_rejected(bad_field: dict[str, Any]) -> None:
    with pytest.raises(InvalidIncidentError):
        make_incident(**bad_field)


def test_effective_priority_equals_severity_when_just_reported() -> None:
    assert make_incident(severity=4).effective_priority(now=100.0, ageing_rate=0.01) == 4.0


def test_effective_priority_grows_with_waiting_time() -> None:
    # severity 2 + 300 s waiting * 0.01 per second = 5.0
    incident = make_incident(severity=2, reported_at=100.0)
    assert incident.effective_priority(now=400.0, ageing_rate=0.01) == pytest.approx(5.0)


def test_effective_priority_never_drops_below_severity() -> None:
    incident = make_incident(severity=2, reported_at=100.0)
    assert incident.effective_priority(now=50.0, ageing_rate=0.01) == 2.0


def test_negative_ageing_rate_is_rejected() -> None:
    with pytest.raises(ValueError, match="ageing_rate"):
        make_incident().effective_priority(now=100.0, ageing_rate=-0.1)


def test_heap_pops_highest_severity_then_earliest_then_lowest_id() -> None:
    heap: list[Incident] = []
    for incident in [
        make_incident(id=1, severity=1, reported_at=0.0),
        make_incident(id=2, severity=5, reported_at=50.0),
        make_incident(id=4, severity=5, reported_at=20.0),
        make_incident(id=3, severity=5, reported_at=20.0),
    ]:
        heapq.heappush(heap, incident)
    assert [heapq.heappop(heap).id for _ in range(4)] == [3, 4, 2, 1]


def test_incident_cannot_be_ordered_against_other_types() -> None:
    with pytest.raises(TypeError):
        _ = make_incident() < 5


def test_station_owns_its_list_of_units() -> None:
    first = Station(id=1, name="Kengeri Fire", kind=StationKind.FIRE, node_id=5)
    second = Station(id=2, name="Kengeri Police", kind=StationKind.POLICE, node_id=6)
    first.add_unit(11)
    assert first.unit_ids == [11]
    assert second.unit_ids == []


def test_station_rejects_the_same_unit_twice() -> None:
    station = Station(id=1, name="Kengeri Fire", kind=StationKind.FIRE, node_id=5)
    station.add_unit(11)
    with pytest.raises(ValueError, match="11"):
        station.add_unit(11)
    assert station.unit_ids == [11]
