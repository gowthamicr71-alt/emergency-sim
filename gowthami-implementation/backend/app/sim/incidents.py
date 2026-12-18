# backend/app/sim/incidents.py   (owner: Gowthami)
"""Poisson incident generator and service times.

Single source of truth for incident types: INCIDENT_SPECS below is read by the database
seed (app/db/seed.py) and by the simulator. Nothing else may copy these numbers.

Model:
  * Arrivals form a homogeneous Poisson process with rate rate_per_hour / 3600 per second.
    Gaps between arrivals are exponential, so counts per hour are Poisson.
  * The place of each incident is drawn with probability proportional to the junction's
    degree (number of roads), so busier junctions are chosen more often.
  * The type is drawn from the guide's probabilities; the required unit type and the mean
    service time follow from the type.
  * Service time on scene is exponential with the type's mean.

All randomness comes from one numpy Generator seeded with `seed`, so the same seed always
gives the same sequence of incidents.

The synthetic nature of this model is important: it shows what the simulator expects, not
what real emergencies look like. See docs/INCIDENT_MODEL.md.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np

from app.sim.entities import Incident, VEHICLE_CLASSES


@dataclass(frozen=True)
class IncidentSpec:
    """One incident type as defined by the guide."""

    code: str
    probability: float        # share of all incidents
    unit_type: str            # the vehicle category it needs (must be in VEHICLE_CLASSES)
    base_severity: int        # 1-5, the centre of the severity distribution
    mean_service_min: float   # mean time on scene, minutes

    @property
    def mean_service_s(self) -> float:
        return self.mean_service_min * 60.0


INCIDENT_SPECS: tuple[IncidentSpec, ...] = (
    IncidentSpec("cardiac", 0.30, "ambulance", 4, 20.0),
    IncidentSpec("accident", 0.35, "ambulance", 3, 25.0),
    IncidentSpec("fire", 0.15, "fire_engine", 4, 40.0),
    IncidentSpec("crime", 0.20, "patrol_car", 2, 15.0),
)
SPEC_BY_CODE: dict[str, IncidentSpec] = {s.code: s for s in INCIDENT_SPECS}


def _validate_specs() -> None:
    """Fail at import time if the table is internally inconsistent."""
    total = sum(s.probability for s in INCIDENT_SPECS)
    if abs(total - 1.0) > 1e-9:
        raise ValueError(f"incident probabilities must sum to 1, got {total}")
    for s in INCIDENT_SPECS:
        if s.unit_type not in VEHICLE_CLASSES:
            raise ValueError(f"{s.code}: unknown unit type {s.unit_type!r}")
        if not 1 <= s.base_severity <= 5:
            raise ValueError(f"{s.code}: base severity must be 1-5")


_validate_specs()


def spec_for(type_name: str) -> IncidentSpec:
    """Look up a type; raises ValueError for unknown names."""
    try:
        return SPEC_BY_CODE[type_name]
    except KeyError:
        raise ValueError(f"unknown incident type {type_name!r}; "
                         f"expected one of {sorted(SPEC_BY_CODE)}") from None


def service_time(type_name: str, rng: np.random.Generator) -> float:
    """Seconds spent on scene: exponential with the type's mean (guide: 20/25/40/15 min)."""
    return float(rng.exponential(spec_for(type_name).mean_service_s))


def draw_severity(base: int, rng: np.random.Generator) -> int:
    """Severity 1-5 around the type's base value, with a little controlled variation."""
    return int(min(5, max(1, round(base + rng.normal(0.0, 0.7)))))


class IncidentGenerator:
    """Seeded Poisson incident source for one simulation run.

    Typical use inside a simulation loop:

        gen = IncidentGenerator(graph, rate_per_hour=6.0, seed=3)
        for incident in gen.due(sim_time):   # every incident whose arrival time has passed
            ...
    """

    def __init__(self, graph, rate_per_hour: float = 6.0, seed: int = 1,
                 start_time: float = 0.0) -> None:
        if rate_per_hour <= 0:
            raise ValueError("rate_per_hour must be > 0")
        if not getattr(graph, "adj", None):
            raise ValueError("graph has no roads")
        self.graph = graph
        self.rate_per_hour = float(rate_per_hour)
        self.seed = seed
        self.rng = np.random.default_rng(seed)
        self._nodes = sorted(graph.adj)
        degree = np.array([len(graph.adj[n]) for n in self._nodes], dtype=float)
        self._node_p = degree / degree.sum()
        self._type_codes = [s.code for s in INCIDENT_SPECS]
        self._type_p = np.array([s.probability for s in INCIDENT_SPECS])
        self._per_second = self.rate_per_hour / 3600.0
        self._next_id = 1
        self._clock = float(start_time)
        self._next_arrival = self._clock + self._gap()
        self._last_due = float(start_time)

    def _gap(self) -> float:
        return float(self.rng.exponential(1.0 / self._per_second))

    def _new_id(self) -> int:
        i = self._next_id
        self._next_id += 1
        return i

    def due(self, t: float) -> list[Incident]:
        """Every incident whose arrival time is <= t that has not been returned yet.

        t must not go backwards; calling with the same t twice returns nothing new.
        """
        if t < self._last_due:
            raise ValueError(f"time went backwards: {t} < {self._last_due}")
        self._last_due = float(t)
        out: list[Incident] = []
        while self._next_arrival <= t:
            out.append(self._draw(self._next_arrival))
            self._next_arrival += self._gap()
        return out

    def _draw(self, arrival: float) -> Incident:
        node = self._nodes[int(self.rng.choice(len(self._nodes), p=self._node_p))]
        code = self._type_codes[int(self.rng.choice(len(self._type_codes), p=self._type_p))]
        s = SPEC_BY_CODE[code]
        return self.make_at(node, code, arrival, severity=draw_severity(s.base_severity, self.rng))

    def make_at(self, node: int, type_name: str, t: float,
                severity: int | None = None) -> Incident:
        """Create an incident at a given junction (used for manual additions and by due())."""
        s = spec_for(type_name)
        if node not in self.graph.pos:
            raise ValueError(f"node {node} is not in the road graph")
        if severity is None:
            severity = s.base_severity
        lat, lon = self.graph.pos[node]
        return Incident(incident_id=self._new_id(), type_name=type_name,
                        required_unit_type=s.unit_type, severity=int(severity),
                        node_id=node, lat=float(lat), lon=float(lon), reported_at=float(t))


def count_by_type(incidents: Iterable[Incident]) -> dict[str, int]:
    """How many incidents of each type (for validation and reports)."""
    counts = {s.code: 0 for s in INCIDENT_SPECS}
    for inc in incidents:
        counts[inc.type_name] = counts.get(inc.type_name, 0) + 1
    return counts
