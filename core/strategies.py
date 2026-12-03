"""Dispatch strategies: which idle unit is sent to an incident.

Two implementations of one interface (the Strategy pattern): the manager can
switch between them while the simulation runs, and the statistics later
compare them.

Thread safety: strategies keep no changing data. The DispatchManager calls
``choose_unit`` while holding its ``_units_lock``, so the units cannot change
during the choice.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from core.exceptions import NoUnitAvailableError, RouteNotFoundError
from core.geo import haversine_m
from core.incident import Incident
from core.vehicles import EdgeLike, Vehicle, VehicleStatus


class TimedRoute(Protocol):
    """A route that knows its total travel time (sim.routing.Route)."""

    @property
    def edges(self) -> Sequence[EdgeLike]:
        """The road segments of the path."""

    @property
    def total_time_s(self) -> float:
        """Normal travel time of the whole route."""


# A router finds a route: router(start node, end node, traffic). In the real
# system this is sim.routing.astar with the road graph filled in. ``traffic`` is
# passed through untouched, so core/ does not need to know its type.
Router = Callable[[int, int, Any], TimedRoute]

# Optional hook for a later ML model: (unit, incident, route) -> predicted seconds.
EtaPredictor = Callable[[Vehicle, Incident, TimedRoute], float]


class DispatchStrategy(ABC):
    """Chooses one unit for an incident."""

    @abstractmethod
    def choose_unit(
        self,
        incident: Incident,
        idle_units: Sequence[Vehicle],
        router: Router,
        traffic: Any,
    ) -> Vehicle:
        """Return the best unit, or raise NoUnitAvailableError if none fits."""

    @staticmethod
    def _candidates(incident: Incident, units: Sequence[Vehicle]) -> list[Vehicle]:
        """Return idle units that can handle the incident, lowest unit id first.

        Sorting by id makes ties go to the lowest id, so runs are repeatable.
        """
        suitable = [
            unit
            for unit in units
            if unit.status is VehicleStatus.IDLE and unit.can_handle(incident.type)
        ]
        if not suitable:
            raise NoUnitAvailableError(f"no idle unit can handle incident {incident.id}")
        return sorted(suitable, key=lambda unit: unit.unit_id)


class NaiveStrategy(DispatchStrategy):
    """Nearest suitable unit in a straight line. Fast, but ignores roads and traffic."""

    def __init__(self, position: Callable[[int], tuple[float, float]]) -> None:
        """``position(node)`` returns (lat, lon); in practice ``RoadGraph.position``."""
        self._position = position

    def choose_unit(
        self,
        incident: Incident,
        idle_units: Sequence[Vehicle],
        router: Router,
        traffic: Any,
    ) -> Vehicle:
        """Return the unit with the shortest straight-line distance."""

        def distance_m(unit: Vehicle) -> float:
            return haversine_m(*self._position(unit.current_node), incident.lat, incident.lon)

        # min() keeps the first of equal values, and candidates are sorted by id.
        return min(self._candidates(incident, idle_units), key=distance_m)


class SmartStrategy(DispatchStrategy):
    """Suitable unit with the shortest A* travel time on today's traffic."""

    def __init__(self, eta_predictor: EtaPredictor | None = None) -> None:
        """``eta_predictor`` (optional) replaces the route time with a prediction.

        TODO(later): plug in the ML ETA model from analytics/ here.
        """
        self._eta_predictor = eta_predictor

    def choose_unit(
        self,
        incident: Incident,
        idle_units: Sequence[Vehicle],
        router: Router,
        traffic: Any,
    ) -> Vehicle:
        """Return the unit that would arrive first; skip units with no route.

        This runs one route search per candidate, so it is slower than the
        naive strategy. That cost is the price of a better choice.
        """
        best: tuple[float, Vehicle] | None = None
        for unit in self._candidates(incident, idle_units):
            try:
                route = router(unit.current_node, incident.node_id, traffic)
            except RouteNotFoundError:
                continue  # this unit cannot reach the incident; try the others
            eta_s = self._arrival_time(unit, incident, route)
            if best is None or eta_s < best[0]:
                best = (eta_s, unit)
        if best is None:
            raise NoUnitAvailableError(f"no idle unit can reach incident {incident.id}")
        return best[1]

    def _arrival_time(self, unit: Vehicle, incident: Incident, route: TimedRoute) -> float:
        """Return the predicted seconds until ``unit`` arrives."""
        if self._eta_predictor is not None:
            return self._eta_predictor(unit, incident, route)
        return route.total_time_s * unit.speed_factor()
