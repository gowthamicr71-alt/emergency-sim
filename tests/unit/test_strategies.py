"""Tests for core/strategies.py: Naive (straight line) and Smart (fastest route)."""

from dataclasses import dataclass, field
from typing import Any

import pytest

from core.exceptions import NoUnitAvailableError, RouteNotFoundError
from core.incident import Incident, IncidentType
from core.strategies import DispatchStrategy, NaiveStrategy, SmartStrategy, TimedRoute
from core.vehicles import Ambulance, FireEngine, Vehicle

# Node positions. The incident is at node 0.
POSITIONS = {
    0: (12.900, 77.480),
    1: (12.901, 77.480),  # about 111 m from the incident
    2: (12.905, 77.480),  # about 556 m
    3: (12.910, 77.480),  # about 1,112 m
}


@dataclass
class FakeRoute:
    total_time_s: float
    edges: list[Any] = field(default_factory=list)


class TableRouter:
    """Route times looked up from a table; missing pairs have no route."""

    def __init__(self, times: dict[int, float]) -> None:
        self.times = times  # start node -> seconds to node 0
        self.calls: list[tuple[int, int, Any]] = []

    def __call__(self, src: int, dst: int, traffic: Any) -> TimedRoute:
        self.calls.append((src, dst, traffic))
        if src not in self.times:
            raise RouteNotFoundError(f"no route from {src}")
        return FakeRoute(self.times[src])


def incident(kind: IncidentType = IncidentType.MEDICAL) -> Incident:
    lat, lon = POSITIONS[0]
    return Incident(id=1, type=kind, severity=3, node_id=0, lat=lat, lon=lon, reported_at=0.0)


def ambulance(unit_id: int, node: int, **extra: Any) -> Ambulance:
    return Ambulance(unit_id=unit_id, current_node=node, home_station_id=1, **extra)


def naive() -> NaiveStrategy:
    return NaiveStrategy(position=POSITIONS.__getitem__)


ANY_ROUTER = TableRouter({1: 1.0, 2: 1.0, 3: 1.0})


# ------------------------------------------------------------ naive


def test_naive_picks_the_nearest_in_a_straight_line() -> None:
    units = [ambulance(10, 3), ambulance(11, 1), ambulance(12, 2)]
    assert naive().choose_unit(incident(), units, ANY_ROUTER, None).unit_id == 11


def test_naive_measures_from_the_incident() -> None:
    """Unit 20 is about 1,085 m west; unit 21 about 108 m east of the incident."""
    positions = {**POSITIONS, 4: (12.900, 77.470), 5: (12.900, 77.481)}
    strategy = NaiveStrategy(position=positions.__getitem__)
    units = [ambulance(20, 4), ambulance(21, 5)]
    assert strategy.choose_unit(incident(), units, ANY_ROUTER, None).unit_id == 21


def test_naive_ignores_traffic_and_does_not_route() -> None:
    router = TableRouter({1: 999.0, 3: 5.0})  # the near one is slow by road
    units = [ambulance(10, 3), ambulance(11, 1)]
    assert naive().choose_unit(incident(), units, router, None).unit_id == 11
    assert router.calls == []


# ------------------------------------------------------------ smart


def test_smart_picks_the_fastest_by_road_even_if_farther_away() -> None:
    router = TableRouter({1: 900.0, 2: 120.0, 3: 300.0})
    units = [ambulance(10, 1), ambulance(11, 2), ambulance(12, 3)]
    assert SmartStrategy().choose_unit(incident(), units, router, None).unit_id == 11


def test_smart_passes_the_traffic_to_the_router() -> None:
    router = TableRouter({1: 10.0})
    traffic = object()
    SmartStrategy().choose_unit(incident(), [ambulance(10, 1)], router, traffic)
    assert router.calls == [(1, 0, traffic)]


def test_smart_uses_each_units_own_speed_factor() -> None:
    """Same road time, but the faster unit (factor 0.5) arrives first."""
    router = TableRouter({1: 100.0, 2: 100.0})
    units = [ambulance(10, 1), ambulance(11, 2, emergency_speed_factor=0.5)]
    assert SmartStrategy().choose_unit(incident(), units, router, None).unit_id == 11


def test_smart_skips_units_that_cannot_reach_the_incident() -> None:
    router = TableRouter({3: 500.0})  # nodes 1 and 2 have no route
    units = [ambulance(10, 1), ambulance(11, 2), ambulance(12, 3)]
    assert SmartStrategy().choose_unit(incident(), units, router, None).unit_id == 12


def test_smart_with_no_reachable_unit_raises() -> None:
    with pytest.raises(NoUnitAvailableError):
        SmartStrategy().choose_unit(incident(), [ambulance(10, 1)], TableRouter({}), None)


def test_eta_predictor_replaces_the_route_time() -> None:
    """Later an ML model can predict arrival times; here a stub prefers unit 12."""
    calls: list[tuple[int, float]] = []

    def predictor(unit: Vehicle, case: Incident, route: TimedRoute) -> float:
        calls.append((unit.unit_id, route.total_time_s))
        return 1.0 if unit.unit_id == 12 else 50.0

    router = TableRouter({1: 10.0, 3: 900.0})
    units = [ambulance(10, 1), ambulance(12, 3)]
    chosen = SmartStrategy(eta_predictor=predictor).choose_unit(incident(), units, router, None)
    assert chosen.unit_id == 12
    assert sorted(calls) == [(10, 10.0), (12, 900.0)]


# ------------------------------------------------------------ shared rules

BOTH = pytest.mark.parametrize("strategy", [naive(), SmartStrategy()], ids=["naive", "smart"])


@BOTH
def test_unsuitable_units_are_never_chosen(strategy: DispatchStrategy) -> None:
    units: list[Vehicle] = [
        FireEngine(unit_id=10, current_node=1, home_station_id=1),
        ambulance(11, 3),
    ]
    assert strategy.choose_unit(incident(), units, ANY_ROUTER, None).unit_id == 11


@BOTH
def test_busy_units_are_never_chosen(strategy: DispatchStrategy) -> None:
    busy = ambulance(10, 1)
    busy.assign(incident())
    chosen = strategy.choose_unit(incident(), [busy, ambulance(11, 3)], ANY_ROUTER, None)
    assert chosen.unit_id == 11


@BOTH
def test_no_suitable_idle_unit_raises(strategy: DispatchStrategy) -> None:
    units: list[Vehicle] = [FireEngine(unit_id=10, current_node=1, home_station_id=1)]
    with pytest.raises(NoUnitAvailableError):
        strategy.choose_unit(incident(), units, ANY_ROUTER, None)
    with pytest.raises(NoUnitAvailableError):
        strategy.choose_unit(incident(), [], ANY_ROUTER, None)


@BOTH
def test_a_tie_goes_to_the_lowest_unit_id(strategy: DispatchStrategy) -> None:
    units = [ambulance(12, 2), ambulance(11, 2)]
    assert strategy.choose_unit(incident(), units, ANY_ROUTER, None).unit_id == 11


def test_strategy_is_abstract() -> None:
    abstract_class: Any = DispatchStrategy
    with pytest.raises(TypeError, match="abstract"):
        abstract_class()
