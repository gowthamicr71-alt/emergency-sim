"""Emergency vehicles: one abstract parent class and three concrete units.

Thread safety: vehicles contain no locks. Once the server runs, they may only
be changed by code holding the DispatchManager's ``_units_lock`` (added in M4).
"""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from typing import Protocol

from core.exceptions import (
    InvalidIncidentError,
    InvalidStateTransitionError,
    UnitAlreadyAssignedError,
)
from core.incident import Incident, IncidentType

# An emergency drive takes 75% of the normal travel time.
DEFAULT_EMERGENCY_SPEED_FACTOR = 0.75

# Adding many small steps can leave a tiny rounding error, for example
# 0.9999999999 of a road instead of 1. Gaps below this many seconds are ignored.
_TIME_TOLERANCE_S = 1e-6


class UnitType(Enum):
    """The kinds of emergency unit."""

    AMBULANCE = "AMBULANCE"
    FIRE_ENGINE = "FIRE_ENGINE"
    POLICE_CAR = "POLICE_CAR"


class VehicleStatus(Enum):
    """What a unit is doing at the moment."""

    IDLE = "IDLE"
    EN_ROUTE = "EN_ROUTE"
    ON_SCENE = "ON_SCENE"
    RETURNING = "RETURNING"


# The state machine: for each status, the statuses a unit may move to next.
# Any change that is not listed here raises InvalidStateTransitionError.
ALLOWED_TRANSITIONS: dict[VehicleStatus, frozenset[VehicleStatus]] = {
    VehicleStatus.IDLE: frozenset({VehicleStatus.EN_ROUTE}),
    # EN_ROUTE -> IDLE is release(): a reserved unit for which no route was found.
    VehicleStatus.EN_ROUTE: frozenset({VehicleStatus.ON_SCENE, VehicleStatus.IDLE}),
    VehicleStatus.ON_SCENE: frozenset({VehicleStatus.RETURNING}),
    VehicleStatus.RETURNING: frozenset({VehicleStatus.IDLE}),
}


# The three Protocols below say which attributes a vehicle needs from a road,
# a route and a graph. The real classes live in sim/ (M2). Describing them here
# means core/ never has to import sim/.
class EdgeLike(Protocol):
    """One road segment from node ``u`` to node ``v``."""

    @property
    def u(self) -> int:
        """Start node."""

    @property
    def v(self) -> int:
        """End node."""

    @property
    def key(self) -> int:
        """Tells apart parallel roads between the same two nodes."""

    @property
    def base_time_s(self) -> float:
        """Travel time in seconds with no traffic."""


class RouteLike(Protocol):
    """A path made of road segments in driving order."""

    @property
    def edges(self) -> Sequence[EdgeLike]:
        """The road segments of the path."""


class GraphLike(Protocol):
    """Anything that knows the current travel time of a road segment."""

    def edge_time(self, edge: EdgeLike) -> float:
        """Return seconds needed for ``edge`` now; infinity if it is closed."""


@dataclass(frozen=True)
class JoinedRoute:
    """A route made by keeping a started edge and adding a new path after it."""

    edges: tuple[EdgeLike, ...]


class Vehicle(ABC):
    """Parent class of all units: holds the state machine and the movement."""

    # Each subclass sets its own type.
    unit_type: UnitType

    def __init__(
        self,
        unit_id: int,
        current_node: int,
        home_station_id: int,
        emergency_speed_factor: float = DEFAULT_EMERGENCY_SPEED_FACTOR,
    ) -> None:
        """Create an idle unit standing at ``current_node``."""
        if not (math.isfinite(emergency_speed_factor) and emergency_speed_factor > 0):
            raise ValueError("emergency speed factor must be a positive number")
        self.unit_id = unit_id
        self.current_node = current_node
        self.home_station_id = home_station_id
        self.status = VehicleStatus.IDLE
        self.incident: Incident | None = None
        self.route: RouteLike | None = None
        self._emergency_speed_factor = emergency_speed_factor
        self._edge_index = 0  # which edge of the route the unit is on
        self._edge_fraction_done = 0.0  # 0.0 = start of that edge, 1.0 = its end

    @abstractmethod
    def speed_factor(self) -> float:
        """Return the multiplier for travel time on an emergency drive."""

    @abstractmethod
    def can_handle(self, incident_type: IncidentType) -> bool:
        """Return True if this unit can respond to ``incident_type``."""

    def assign(self, incident: Incident, route: RouteLike | None = None) -> None:
        """Reserve this unit for ``incident`` and, if given, start its route.

        The route may be left out and added later with ``set_route``. This lets
        the DispatchManager reserve a unit first and do the slow route search
        after releasing its lock.
        """
        if self.incident is not None:
            raise UnitAlreadyAssignedError(f"unit {self.unit_id} already has an incident")
        if not self.can_handle(incident.type):
            raise InvalidIncidentError(
                f"unit {self.unit_id} cannot handle {incident.type.value} incidents"
            )
        self._check_transition(VehicleStatus.EN_ROUTE)
        self._check_route_start(route)
        # All checks passed, so from here on nothing can fail half-way.
        self.status = VehicleStatus.EN_ROUTE
        self.incident = incident
        self._replace_route(route)

    def set_route(self, route: RouteLike) -> None:
        """Give a moving unit a new route that starts at its current node.

        Progress on an unfinished edge is lost: the new route is driven from
        ``current_node``, which is the last node the unit passed.
        """
        if self.status not in (VehicleStatus.EN_ROUTE, VehicleStatus.RETURNING):
            raise InvalidStateTransitionError(
                f"unit {self.unit_id} cannot take a route while {self.status.value}"
            )
        self._check_route_start(route)
        self._replace_route(route)

    def next_free_node(self) -> int:
        """Return the node where a new path can start without losing progress.

        On a half-driven edge this is the end of that edge; otherwise it is
        the node the unit stands on.
        """
        if self.route is None or self._edge_index >= len(self.route.edges):
            return self.current_node
        if self._edge_fraction_done > 0.0:
            return self.route.edges[self._edge_index].v
        return self.current_node

    def edges_ahead(self) -> list[EdgeLike]:
        """Return the edges still to drive after ``next_free_node`` (a new list)."""
        if self.route is None:
            return []
        first = self._edge_index + (1 if self._edge_fraction_done > 0.0 else 0)
        return list(self.route.edges[first:])

    def change_route_ahead(self, route: RouteLike) -> None:
        """Replace ``edges_ahead`` with ``route``, keeping progress on a started edge.

        Used for re-routing around traffic. ``route`` must start at
        ``next_free_node``.
        """
        if self.status not in (VehicleStatus.EN_ROUTE, VehicleStatus.RETURNING):
            raise InvalidStateTransitionError(
                f"unit {self.unit_id} cannot change route while {self.status.value}"
            )
        start = self.next_free_node()
        if route.edges and route.edges[0].u != start:
            raise ValueError(f"route must start at node {start}")
        if self.route is None or self._edge_fraction_done == 0.0:
            self._replace_route(route)
            return
        started_edge = self.route.edges[self._edge_index]
        fraction_done = self._edge_fraction_done
        self._replace_route(JoinedRoute((started_edge, *route.edges)))
        self._edge_fraction_done = fraction_done

    def advance(self, dt_seconds: float, graph: GraphLike) -> bool:
        """Drive for ``dt_seconds``; return True if the end of the route is reached.

        A long step may cross several edges. Parked units, and units still
        waiting for a route, stay where they are and return False.
        """
        if not (math.isfinite(dt_seconds) and dt_seconds >= 0):
            raise ValueError("dt_seconds must be zero or more seconds")
        if self.route is None:
            return False

        # Sirens are used only on the way to an incident, not on the way home.
        factor = self.speed_factor() if self.status is VehicleStatus.EN_ROUTE else 1.0
        time_left = dt_seconds
        while self._edge_index < len(self.route.edges):
            edge = self.route.edges[self._edge_index]
            edge_time = graph.edge_time(edge) * factor
            time_to_finish_edge = edge_time * (1.0 - self._edge_fraction_done)
            if time_to_finish_edge > time_left + _TIME_TOLERANCE_S:
                # A closed edge has infinite time, so this adds 0: the unit waits.
                self._edge_fraction_done += time_left / edge_time
                return False
            time_left = max(0.0, time_left - time_to_finish_edge)
            self.current_node = edge.v
            self._edge_index += 1
            self._edge_fraction_done = 0.0
        return True

    def arrive(self) -> None:
        """Finish a drive: EN_ROUTE becomes ON_SCENE, RETURNING becomes IDLE."""
        if self.status is VehicleStatus.RETURNING:
            next_status = VehicleStatus.IDLE
        else:
            next_status = VehicleStatus.ON_SCENE
        self._check_transition(next_status)
        if self.route is None or self._edge_index < len(self.route.edges):
            raise InvalidStateTransitionError(
                f"unit {self.unit_id} has not reached the end of its route"
            )
        self.status = next_status
        self._replace_route(None)

    def release(self) -> None:
        """Cancel a reservation: a unit on its way becomes idle again.

        Used when no route to the incident can be found after the unit was
        reserved. Only an EN_ROUTE unit can be released; a RETURNING unit uses
        ``arrive`` to become idle.
        """
        if self.status is not VehicleStatus.EN_ROUTE:
            raise InvalidStateTransitionError(
                f"unit {self.unit_id} cannot be released while {self.status.value}"
            )
        self._check_transition(VehicleStatus.IDLE)
        self.status = VehicleStatus.IDLE
        self.incident = None
        self._replace_route(None)

    def complete(self) -> None:
        """Finish the work on scene; the unit may now drive home."""
        self._check_transition(VehicleStatus.RETURNING)
        self.status = VehicleStatus.RETURNING
        self.incident = None

    def _check_transition(self, new_status: VehicleStatus) -> None:
        """Raise an error if the state machine does not allow ``new_status``."""
        if new_status not in ALLOWED_TRANSITIONS[self.status]:
            raise InvalidStateTransitionError(
                f"unit {self.unit_id} cannot go from {self.status.value} to {new_status.value}"
            )

    def _check_route_start(self, route: RouteLike | None) -> None:
        """Raise an error if a route does not start where the unit is."""
        if route is not None and route.edges and route.edges[0].u != self.current_node:
            raise ValueError(f"route must start at node {self.current_node}")

    def _replace_route(self, route: RouteLike | None) -> None:
        """Store a route and restart the progress counters."""
        self.route = route
        self._edge_index = 0
        self._edge_fraction_done = 0.0


class Ambulance(Vehicle):
    """Responds to medical emergencies and traffic accidents."""

    unit_type = UnitType.AMBULANCE

    def speed_factor(self) -> float:
        """Return the configured emergency factor."""
        return self._emergency_speed_factor

    def can_handle(self, incident_type: IncidentType) -> bool:
        """Return True for medical emergencies and traffic accidents."""
        return incident_type in (IncidentType.MEDICAL, IncidentType.TRAFFIC_ACCIDENT)


class FireEngine(Vehicle):
    """Responds to fires."""

    unit_type = UnitType.FIRE_ENGINE

    def speed_factor(self) -> float:
        """Return the configured emergency factor."""
        return self._emergency_speed_factor

    def can_handle(self, incident_type: IncidentType) -> bool:
        """Return True for fires."""
        return incident_type is IncidentType.FIRE


class PoliceCar(Vehicle):
    """Responds to crimes."""

    unit_type = UnitType.POLICE_CAR

    def speed_factor(self) -> float:
        """Return the configured emergency factor."""
        return self._emergency_speed_factor

    def can_handle(self, incident_type: IncidentType) -> bool:
        """Return True for crimes."""
        return incident_type is IncidentType.CRIME
