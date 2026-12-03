"""Tests for core/vehicles.py: polymorphism, state machine and movement."""

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pytest

from core.exceptions import (
    InvalidIncidentError,
    InvalidStateTransitionError,
    UnitAlreadyAssignedError,
)
from core.incident import Incident, IncidentType
from core.vehicles import Ambulance, EdgeLike, FireEngine, PoliceCar, Vehicle, VehicleStatus


@dataclass(frozen=True)
class FakeEdge:
    """A road segment with the same fields the real graph edge will have."""

    u: int
    v: int
    base_time_s: float = 100.0
    key: int = 0


@dataclass
class FakeRoute:
    edges: list[FakeEdge]


@dataclass
class FakeGraph:
    """Returns each edge's base time, or infinity if the edge is closed."""

    closed: set[tuple[int, int]] = field(default_factory=set)
    slowdown: float = 1.0

    def edge_time(self, edge: EdgeLike) -> float:
        if (edge.u, edge.v) in self.closed:
            return math.inf
        return edge.base_time_s * self.slowdown


GRAPH = FakeGraph()


def make_incident(kind: IncidentType = IncidentType.MEDICAL) -> Incident:
    return Incident(id=1, type=kind, severity=3, node_id=3, lat=12.91, lon=77.48, reported_at=0.0)


def make_ambulance(**changes: Any) -> Ambulance:
    fields: dict[str, Any] = {"unit_id": 7, "current_node": 1, "home_station_id": 2}
    fields.update(changes)
    return Ambulance(**fields)


def route_1_to_3() -> FakeRoute:
    return FakeRoute([FakeEdge(1, 2), FakeEdge(2, 3)])


def ambulance_in(status: VehicleStatus) -> Ambulance:
    """Drive a fresh ambulance into ``status`` using only its public methods."""
    unit = make_ambulance()
    if status is VehicleStatus.IDLE:
        return unit
    unit.assign(make_incident(), FakeRoute([]))
    if status is VehicleStatus.EN_ROUTE:
        return unit
    unit.arrive()
    if status is VehicleStatus.ON_SCENE:
        return unit
    unit.complete()
    unit.set_route(FakeRoute([]))
    return unit


# ------------------------------------------------------------ polymorphism


def test_vehicle_is_abstract() -> None:
    abstract_class: Any = Vehicle
    with pytest.raises(TypeError, match="abstract"):
        abstract_class(unit_id=1, current_node=1, home_station_id=1)


@pytest.mark.parametrize(
    ("unit_class", "handled"),
    [
        (Ambulance, {IncidentType.MEDICAL, IncidentType.TRAFFIC_ACCIDENT}),
        (FireEngine, {IncidentType.FIRE}),
        (PoliceCar, {IncidentType.CRIME}),
    ],
)
def test_each_unit_handles_only_its_own_incidents(
    unit_class: type[Vehicle], handled: set[IncidentType]
) -> None:
    unit = unit_class(unit_id=1, current_node=1, home_station_id=1)
    assert {kind for kind in IncidentType if unit.can_handle(kind)} == handled


@pytest.mark.parametrize("kind", list(IncidentType))
def test_every_incident_type_has_a_suitable_unit(kind: IncidentType) -> None:
    units: list[Vehicle] = [
        Ambulance(unit_id=1, current_node=1, home_station_id=1),
        FireEngine(unit_id=2, current_node=1, home_station_id=2),
        PoliceCar(unit_id=3, current_node=1, home_station_id=3),
    ]
    assert any(unit.can_handle(kind) for unit in units)


@pytest.mark.parametrize("bad_factor", [0.0, -0.5, math.inf, math.nan])
def test_bad_speed_factor_is_rejected(bad_factor: float) -> None:
    with pytest.raises(ValueError, match="speed"):
        make_ambulance(emergency_speed_factor=bad_factor)


# ------------------------------------------------------------ state machine


def test_full_job_cycle() -> None:
    unit = make_ambulance()
    assert unit.status is VehicleStatus.IDLE
    incident = make_incident()
    unit.assign(incident, FakeRoute([]))
    assert (unit.status, unit.incident) == (VehicleStatus.EN_ROUTE, incident)
    unit.arrive()
    assert unit.status is VehicleStatus.ON_SCENE
    unit.complete()
    assert (unit.status, unit.incident, unit.route) == (VehicleStatus.RETURNING, None, None)
    unit.set_route(FakeRoute([]))
    unit.arrive()
    assert (unit.status, unit.route) == (VehicleStatus.IDLE, None)


@pytest.mark.parametrize(
    ("status", "action", "error"),
    [
        (VehicleStatus.IDLE, "arrive", InvalidStateTransitionError),
        (VehicleStatus.IDLE, "complete", InvalidStateTransitionError),
        (VehicleStatus.IDLE, "set_route", InvalidStateTransitionError),
        (VehicleStatus.EN_ROUTE, "assign", UnitAlreadyAssignedError),
        (VehicleStatus.EN_ROUTE, "complete", InvalidStateTransitionError),
        (VehicleStatus.ON_SCENE, "assign", UnitAlreadyAssignedError),
        (VehicleStatus.ON_SCENE, "arrive", InvalidStateTransitionError),
        (VehicleStatus.ON_SCENE, "set_route", InvalidStateTransitionError),
        (VehicleStatus.RETURNING, "assign", InvalidStateTransitionError),
        (VehicleStatus.RETURNING, "complete", InvalidStateTransitionError),
    ],
)
def test_forbidden_action_raises_and_changes_nothing(
    status: VehicleStatus, action: str, error: type[Exception]
) -> None:
    unit = ambulance_in(status)
    before = (unit.status, unit.incident, unit.route, unit.current_node)
    actions: dict[str, Callable[[], None]] = {
        "assign": lambda: unit.assign(make_incident(), FakeRoute([])),
        "arrive": unit.arrive,
        "complete": unit.complete,
        "set_route": lambda: unit.set_route(FakeRoute([])),
    }
    with pytest.raises(error):
        actions[action]()
    assert (unit.status, unit.incident, unit.route, unit.current_node) == before


def test_assigning_an_unsuitable_incident_leaves_the_unit_idle() -> None:
    unit = make_ambulance()
    with pytest.raises(InvalidIncidentError):
        unit.assign(make_incident(IncidentType.FIRE), FakeRoute([]))
    assert (unit.status, unit.incident) == (VehicleStatus.IDLE, None)


def test_route_must_start_where_the_unit_is() -> None:
    unit = make_ambulance(current_node=9)
    with pytest.raises(ValueError, match="start"):
        unit.assign(make_incident(), route_1_to_3())
    assert (unit.status, unit.incident) == (VehicleStatus.IDLE, None)


def test_unit_cannot_arrive_before_finishing_its_route() -> None:
    unit = make_ambulance()
    unit.assign(make_incident(), route_1_to_3())
    unit.advance(10.0, GRAPH)
    with pytest.raises(InvalidStateTransitionError):
        unit.arrive()


def test_reserved_unit_gets_its_route_later() -> None:
    unit = make_ambulance()
    unit.assign(make_incident())
    assert unit.status is VehicleStatus.EN_ROUTE
    assert unit.advance(1000.0, GRAPH) is False
    with pytest.raises(InvalidStateTransitionError):
        unit.arrive()
    unit.set_route(route_1_to_3())
    assert unit.advance(150.0, GRAPH) is True
    unit.arrive()
    assert unit.current_node == 3


# ------------------------------------------------------------ movement
# Each edge takes 100 s normally, so 75 s at the emergency factor of 0.75.


def test_emergency_drive_uses_the_speed_factor() -> None:
    unit = make_ambulance()
    unit.assign(make_incident(), route_1_to_3())
    assert unit.advance(74.0, GRAPH) is False
    assert unit.current_node == 1
    assert unit.advance(1.0, GRAPH) is False
    assert unit.current_node == 2
    assert unit.advance(75.0, GRAPH) is True
    assert unit.current_node == 3


@pytest.mark.parametrize(
    ("unit_class", "kind"),
    [
        (Ambulance, IncidentType.MEDICAL),
        (FireEngine, IncidentType.FIRE),
        (PoliceCar, IncidentType.CRIME),
    ],
)
def test_every_unit_type_drives_faster_on_an_emergency(
    unit_class: type[Vehicle], kind: IncidentType
) -> None:
    unit = unit_class(unit_id=1, current_node=1, home_station_id=1)
    unit.assign(make_incident(kind), route_1_to_3())
    assert unit.advance(149.0, GRAPH) is False
    assert unit.advance(1.0, GRAPH) is True


def test_speed_factor_is_configurable() -> None:
    unit = make_ambulance(emergency_speed_factor=0.5)
    unit.assign(make_incident(), route_1_to_3())
    unit.advance(50.0, GRAPH)
    assert unit.current_node == 2


def test_one_long_step_can_cross_several_edges() -> None:
    unit = make_ambulance()
    unit.assign(make_incident(), route_1_to_3())
    assert unit.advance(1000.0, GRAPH) is True
    assert unit.current_node == 3


def test_many_small_steps_equal_one_big_step() -> None:
    unit = make_ambulance()
    unit.assign(make_incident(), route_1_to_3())
    results = [unit.advance(0.1, GRAPH) for _ in range(1500)]  # 150 s = the whole route
    assert results == [False] * 1499 + [True]


def test_returning_unit_drives_at_normal_speed() -> None:
    unit = ambulance_in(VehicleStatus.RETURNING)
    unit.set_route(route_1_to_3())
    unit.advance(99.0, GRAPH)
    assert unit.current_node == 1
    unit.advance(1.0, GRAPH)
    assert unit.current_node == 2


def test_unit_waits_at_a_closed_road_and_continues_when_it_reopens() -> None:
    graph = FakeGraph(closed={(2, 3)})
    unit = make_ambulance()
    unit.assign(make_incident(), route_1_to_3())
    assert unit.advance(1000.0, graph) is False
    assert unit.current_node == 2
    graph.closed.clear()
    assert unit.advance(74.0, graph) is False
    assert unit.advance(1.0, graph) is True


def test_slower_traffic_applies_only_to_the_rest_of_the_edge() -> None:
    slow_graph = FakeGraph(slowdown=2.0)
    unit = make_ambulance()
    unit.assign(make_incident(), FakeRoute([FakeEdge(1, 2)]))
    unit.advance(37.5, GRAPH)  # half of the edge is done
    assert unit.advance(74.0, slow_graph) is False  # the other half now needs 75 s
    assert unit.advance(1.0, slow_graph) is True


def test_new_route_replaces_the_old_one() -> None:
    unit = make_ambulance()
    unit.assign(make_incident(), route_1_to_3())
    unit.advance(75.0, GRAPH)
    unit.set_route(FakeRoute([FakeEdge(2, 5)]))
    assert unit.advance(75.0, GRAPH) is True
    assert unit.current_node == 5


def test_set_route_must_start_at_the_current_node() -> None:
    unit = make_ambulance()
    unit.assign(make_incident(), route_1_to_3())
    with pytest.raises(ValueError, match="start"):
        unit.set_route(FakeRoute([FakeEdge(2, 5)]))


@pytest.mark.parametrize("status", [VehicleStatus.IDLE, VehicleStatus.ON_SCENE])
def test_parked_unit_does_not_move(status: VehicleStatus) -> None:
    unit = ambulance_in(status)
    assert unit.advance(1000.0, GRAPH) is False
    assert unit.current_node == 1


@pytest.mark.parametrize("bad_time", [-1.0, math.nan, math.inf])
def test_bad_time_step_is_rejected(bad_time: float) -> None:
    with pytest.raises(ValueError, match="dt_seconds"):
        make_ambulance().advance(bad_time, GRAPH)


# ------------------------------------------------------------ release


def test_reserved_unit_can_be_released_if_no_route_is_found() -> None:
    unit = make_ambulance()
    unit.assign(make_incident())
    unit.release()
    assert (unit.status, unit.incident, unit.route) == (VehicleStatus.IDLE, None, None)
    unit.assign(make_incident())  # it can be used again
    assert unit.status is VehicleStatus.EN_ROUTE


@pytest.mark.parametrize(
    "status", [VehicleStatus.IDLE, VehicleStatus.ON_SCENE, VehicleStatus.RETURNING]
)
def test_only_a_unit_on_its_way_can_be_released(status: VehicleStatus) -> None:
    unit = ambulance_in(status)
    before = (unit.status, unit.incident, unit.route)
    with pytest.raises(InvalidStateTransitionError):
        unit.release()
    assert (unit.status, unit.incident, unit.route) == before


# ------------------------------------------------------------ changing the route ahead (M6)


def test_route_ahead_of_a_unit_standing_on_a_node() -> None:
    unit = make_ambulance()
    unit.assign(make_incident(), route_1_to_3())
    assert unit.next_free_node() == 1
    assert unit.edges_ahead() == [FakeEdge(1, 2), FakeEdge(2, 3)]


def test_a_started_edge_is_not_part_of_the_route_ahead() -> None:
    unit = make_ambulance(emergency_speed_factor=1.0)
    unit.assign(make_incident(), route_1_to_3())
    unit.advance(30.0, GRAPH)  # 30% along edge 1->2
    assert unit.current_node == 1
    assert unit.next_free_node() == 2
    assert unit.edges_ahead() == [FakeEdge(2, 3)]


def test_changing_the_route_ahead_keeps_progress_on_the_current_edge() -> None:
    unit = make_ambulance(emergency_speed_factor=1.0)
    unit.assign(make_incident(), route_1_to_3())
    unit.advance(30.0, GRAPH)
    unit.change_route_ahead(FakeRoute([FakeEdge(2, 4), FakeEdge(4, 3)]))
    assert unit.edges_ahead() == [FakeEdge(2, 4), FakeEdge(4, 3)]
    assert not unit.advance(69.0, GRAPH)  # 70 s were left on edge 1->2
    assert unit.current_node == 1
    assert not unit.advance(1.0, GRAPH)
    assert unit.current_node == 2
    assert unit.advance(200.0, GRAPH)
    assert unit.current_node == 3


def test_changing_the_route_ahead_at_a_node_replaces_the_whole_route() -> None:
    unit = make_ambulance(emergency_speed_factor=1.0)
    unit.assign(make_incident(), route_1_to_3())
    unit.advance(100.0, GRAPH)  # exactly at node 2
    unit.change_route_ahead(FakeRoute([FakeEdge(2, 4)]))
    assert unit.next_free_node() == 2
    assert unit.advance(100.0, GRAPH)
    assert unit.current_node == 4


def test_route_ahead_must_start_at_the_next_free_node() -> None:
    unit = make_ambulance(emergency_speed_factor=1.0)
    unit.assign(make_incident(), route_1_to_3())
    unit.advance(30.0, GRAPH)
    with pytest.raises(ValueError, match="node 2"):
        unit.change_route_ahead(FakeRoute([FakeEdge(1, 4)]))
    assert unit.edges_ahead() == [FakeEdge(2, 3)]


@pytest.mark.parametrize("status", [VehicleStatus.IDLE, VehicleStatus.ON_SCENE])
def test_only_moving_units_can_change_route(status: VehicleStatus) -> None:
    unit = ambulance_in(status)
    with pytest.raises(InvalidStateTransitionError):
        unit.change_route_ahead(FakeRoute([]))


def test_unit_without_a_route_has_nothing_ahead() -> None:
    unit = make_ambulance()
    assert unit.edges_ahead() == []
    assert unit.next_free_node() == 1


def test_finished_route_has_nothing_ahead() -> None:
    unit = make_ambulance(emergency_speed_factor=1.0)
    unit.assign(make_incident(), route_1_to_3())
    assert unit.advance(500.0, GRAPH)
    assert unit.edges_ahead() == []
    assert unit.next_free_node() == 3
