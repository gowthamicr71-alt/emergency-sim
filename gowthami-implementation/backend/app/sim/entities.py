# ============================================================================
# MARKED COPY of Macario's file. Owner: Macario. Copied here only so Gowthami's
# modules can run and be tested before the team repository is merged.
# Do not edit this copy for Gowthami's work; send changes to Macario instead.
# ============================================================================
# backend/app/sim/entities.py   (owner: Macario)
"""The nouns of the simulator: vehicles, incidents and stations.

A vehicle can only change status in the legal order

    idle -> en_route -> on_scene -> returning -> idle

and every change goes through a method that checks it first. If a check fails the
method raises and leaves the vehicle exactly as it was, so the engine can never put a
unit into a half-updated state.

OOP ideas, for the viva:
    Abstraction    Vehicle is abstract; only a real kind of vehicle can be created.
    Inheritance    Ambulance, FireEngine and PoliceCar reuse every Vehicle method.
    Polymorphism   The engine reads v.unit_type and v.speed_factor without knowing the subclass.
    Encapsulation  _status is private; it changes only through the lifecycle methods.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import ClassVar, Sequence

UNIT_STATUSES: tuple[str, ...] = ("idle", "en_route", "on_scene", "returning")

# The only legal status changes (a small state machine of its own).
ALLOWED: dict[str, frozenset[str]] = {
    "idle": frozenset({"en_route"}),
    "en_route": frozenset({"on_scene"}),
    "on_scene": frozenset({"returning"}),
    "returning": frozenset({"idle"}),
}

INCIDENT_STATUSES: tuple[str, ...] = ("waiting", "assigned", "on_scene", "closed")
STATION_TYPES: tuple[str, ...] = ("hospital", "fire", "police")
# Which vehicles live at which kind of station.
STATION_UNIT_TYPE: dict[str, str] = {"hospital": "ambulance", "fire": "fire_engine",
                                     "police": "patrol_car"}


class InvalidTransitionError(ValueError):
    """A vehicle was asked to change status in an order the lifecycle does not allow."""


class InvalidRouteError(ValueError):
    """A route handed to a vehicle is empty, malformed or does not start where the vehicle is."""


def _validated_path(path: Sequence[int], start: int, end: int | None = None) -> list[int]:
    """Return the path as a list of ints, or raise InvalidRouteError explaining what is wrong."""
    if isinstance(path, (str, bytes)) or not isinstance(path, Sequence):
        raise InvalidRouteError("a route must be a list of node ids")
    nodes = list(path)
    if not nodes:
        raise InvalidRouteError("a route needs at least one node")
    if not all(isinstance(n, int) and not isinstance(n, bool) for n in nodes):
        raise InvalidRouteError("every node id in a route must be an int")
    if nodes[0] != start:
        raise InvalidRouteError(f"route starts at node {nodes[0]}, but the vehicle is at {start}")
    if end is not None and nodes[-1] != end:
        raise InvalidRouteError(f"route ends at node {nodes[-1]}, expected {end}")
    return nodes


class Vehicle(ABC):
    """Base class for every emergency unit. Cannot be created directly."""

    def __init__(self, unit_id: int, home_node: int) -> None:
        self.unit_id: int = int(unit_id)
        self.home_node: int = int(home_node)
        self.current_node: int = int(home_node)
        self._status: str = "idle"           # private: change it only through methods
        self.path: list[int] = []
        self.path_index: int = 0
        self.edge_time_left: float = 0.0
        self.edge_time_total: float = 0.0
        self.incident_id: int | None = None

    @property
    @abstractmethod
    def unit_type(self) -> str:
        """'ambulance', 'fire_engine' or 'patrol_car'."""

    @property
    @abstractmethod
    def speed_factor(self) -> float:
        """Multiplies travel time on every road (< 1 means faster than normal traffic)."""

    @property
    def status(self) -> str:
        return self._status

    def is_free(self) -> bool:
        """True only when the unit can be dispatched right now."""
        return self._status == "idle"

    def _check(self, new: str) -> None:
        if new not in ALLOWED[self._status]:
            raise InvalidTransitionError(
                f"unit {self.unit_id}: {self._status} -> {new} is not allowed")

    def _start_path(self, nodes: list[int]) -> None:
        self.path, self.path_index = nodes, 0
        self.edge_time_left = self.edge_time_total = 0.0

    def assign(self, incident_id: int, path: Sequence[int]) -> None:
        """Send an idle unit to an incident along path (path[0] must be where the unit is)."""
        self._check("en_route")
        if self.incident_id is not None:       # defensive: idle units never hold an incident
            raise InvalidTransitionError(f"unit {self.unit_id} is already serving an incident")
        nodes = _validated_path(path, self.current_node)
        # every check passed: now change state in one go
        self._status = "en_route"
        self.incident_id = int(incident_id)
        self._start_path(nodes)

    def arrive(self) -> None:
        """The unit reached the incident."""
        self._check("on_scene")
        self._status = "on_scene"

    def start_return(self, path: Sequence[int]) -> None:
        """Drive home from the scene; path must start here and end at the home node."""
        self._check("returning")
        nodes = _validated_path(path, self.current_node, self.home_node)
        self._status = "returning"
        self.incident_id = None                 # the incident is finished for this unit
        self._start_path(nodes)

    def finish_return(self) -> None:
        """The unit is home and can be dispatched again."""
        self._check("idle")
        self._status = "idle"
        self.current_node = self.home_node
        self.incident_id = None
        self._start_path([])

    def __repr__(self) -> str:
        return f"{type(self).__name__}({self.unit_id}, {self._status})"


class Ambulance(Vehicle):
    unit_type: ClassVar[str] = "ambulance"
    speed_factor: ClassVar[float] = 0.75


class FireEngine(Vehicle):
    unit_type: ClassVar[str] = "fire_engine"
    speed_factor: ClassVar[float] = 0.80       # heavy, slower through traffic


class PoliceCar(Vehicle):
    unit_type: ClassVar[str] = "patrol_car"
    speed_factor: ClassVar[float] = 0.70


VEHICLE_CLASSES: dict[str, type[Vehicle]] = {
    "ambulance": Ambulance, "fire_engine": FireEngine, "patrol_car": PoliceCar}


def make_vehicle(unit_type: str, unit_id: int, home_node: int) -> Vehicle:
    """Factory: build the right subclass from its type name."""
    try:
        cls = VEHICLE_CLASSES[unit_type]
    except KeyError:
        raise ValueError(f"unknown unit type {unit_type!r}; "
                         f"expected one of {sorted(VEHICLE_CLASSES)}") from None
    return cls(unit_id, home_node)


@dataclass
class Incident:
    """One emergency. Times are simulated seconds since midnight of day 0."""

    incident_id: int
    type_name: str
    required_unit_type: str
    severity: int
    node_id: int
    lat: float
    lon: float
    reported_at: float
    status: str = "waiting"
    assigned_at: float | None = None
    arrived_at: float | None = None
    db_id: int | None = None

    def __post_init__(self) -> None:
        if self.required_unit_type not in VEHICLE_CLASSES:
            raise ValueError(f"unknown required_unit_type {self.required_unit_type!r}")
        if not 1 <= int(self.severity) <= 5:
            raise ValueError(f"severity must be 1-5, got {self.severity}")
        if self.status not in INCIDENT_STATUSES:
            raise ValueError(f"unknown incident status {self.status!r}")
        if not (-90 <= self.lat <= 90 and -180 <= self.lon <= 180):
            raise ValueError(f"invalid coordinates ({self.lat}, {self.lon})")


@dataclass
class Station:
    """A hospital, fire station or police station, snapped to its nearest road node."""

    station_id: int
    name: str
    type: str
    lat: float
    lon: float
    node_id: int

    def __post_init__(self) -> None:
        if self.type not in STATION_TYPES:
            raise ValueError(f"station type must be one of {STATION_TYPES}, got {self.type!r}")
        if not (-90 <= self.lat <= 90 and -180 <= self.lon <= 180):
            raise ValueError(f"invalid coordinates ({self.lat}, {self.lon})")

    @property
    def unit_type(self) -> str:
        """The kind of vehicle based at this station."""
        return STATION_UNIT_TYPE[self.type]
