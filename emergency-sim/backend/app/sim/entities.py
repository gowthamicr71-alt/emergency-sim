# COPY of Macario's file, taken from his guide so Gowthami's code can run.
# Macario owns it: don't commit your copy; use his version once it is on main.
# backend/app/sim/entities.py
from abc import ABC, abstractmethod
from dataclasses import dataclass

# The only legal status changes (a small state machine of its own)
ALLOWED = {
    "idle": {"en_route"},
    "en_route": {"on_scene"},
    "on_scene": {"returning"},
    "returning": {"idle"},
}

class Vehicle(ABC):
    """Base class for every emergency unit. Not created directly."""

    def __init__(self, unit_id, home_node):
        self.unit_id = unit_id
        self.home_node = home_node
        self.current_node = home_node
        self._status = "idle"                # private: change it only through methods
        self.path, self.path_index = [], 0
        self.edge_time_left = self.edge_time_total = 0.0
        self.incident_id = None

    @property
    @abstractmethod
    def unit_type(self) -> str: ...

    @property
    @abstractmethod
    def speed_factor(self) -> float: ...    # multiplies travel time (< 1 = faster)

    @property
    def status(self):
        return self._status

    def _set_status(self, new):
        if new not in ALLOWED[self._status]:
            raise ValueError(f"unit {self.unit_id}: {self._status} -> {new} is not allowed")
        self._status = new

    def _start_path(self, path):
        self.path, self.path_index = list(path), 0
        self.edge_time_left = self.edge_time_total = 0.0

    def assign(self, incident_id, path):
        self._set_status("en_route")
        self.incident_id = incident_id
        self._start_path(path)

    def arrive(self):
        self._set_status("on_scene")

    def start_return(self, path):
        self._set_status("returning")
        self.incident_id = None
        self._start_path(path)

    def finish_return(self):
        self._set_status("idle")
        self.path = []

    def is_free(self):
        return self._status == "idle"

    def __repr__(self):
        return f"{type(self).__name__}({self.unit_id}, {self._status})"

class Ambulance(Vehicle):
    unit_type = "ambulance"
    speed_factor = 0.75

class FireEngine(Vehicle):
    unit_type = "fire_engine"
    speed_factor = 0.80                       # heavy, slower through traffic

class PoliceCar(Vehicle):
    unit_type = "patrol_car"
    speed_factor = 0.70

_CLASSES = {"ambulance": Ambulance, "fire_engine": FireEngine, "patrol_car": PoliceCar}

def make_vehicle(unit_type, unit_id, home_node):
    """Factory: build the right subclass from a type name."""
    return _CLASSES[unit_type](unit_id, home_node)

@dataclass
class Incident:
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

@dataclass
class Station:
    station_id: int
    name: str
    type: str
    lat: float
    lon: float
    node_id: int
