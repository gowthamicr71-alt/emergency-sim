"""Incidents reported by dispatchers and the stations that own units.

Thread safety: these objects contain no locks. Once the server runs, they may
only be changed by code holding the DispatchManager locks (added in M4).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from core.exceptions import InvalidIncidentError

MIN_SEVERITY = 1
MAX_SEVERITY = 5


class IncidentType(Enum):
    """The kinds of emergency that can be reported."""

    MEDICAL = "MEDICAL"
    TRAFFIC_ACCIDENT = "TRAFFIC_ACCIDENT"
    FIRE = "FIRE"
    CRIME = "CRIME"


class IncidentStatus(Enum):
    """Where an incident is in its life: waiting, being handled, or finished."""

    OPEN = "OPEN"
    DISPATCHED = "DISPATCHED"
    RESOLVED = "RESOLVED"


class StationKind(Enum):
    """The kinds of station that own units."""

    HOSPITAL = "HOSPITAL"
    FIRE = "FIRE"
    POLICE = "POLICE"


# eq=False keeps Python's default identity comparison: two Incident objects are
# equal only if they are the same object. It also keeps incidents hashable.
@dataclass(eq=False)
class Incident:
    """One emergency. Severity 5 is the most serious, 1 the least.

    ``reported_at`` is simulation time in seconds since the run started.
    """

    id: int
    type: IncidentType
    severity: int
    node_id: int
    lat: float
    lon: float
    reported_at: float
    status: IncidentStatus = IncidentStatus.OPEN

    def __post_init__(self) -> None:
        """Reject bad values as soon as the incident is created."""
        if self.id < 1:
            raise InvalidIncidentError("id must be a positive number")
        if not isinstance(self.type, IncidentType):
            raise InvalidIncidentError("type must be an IncidentType")
        # type() is used, not isinstance(), because True counts as an int in Python.
        if type(self.severity) is not int or not MIN_SEVERITY <= self.severity <= MAX_SEVERITY:
            raise InvalidIncidentError("severity must be a whole number from 1 to 5")
        # NaN fails every comparison, so these range checks reject it too.
        if not -90 <= self.lat <= 90:
            raise InvalidIncidentError("lat must be between -90 and 90")
        if not -180 <= self.lon <= 180:
            raise InvalidIncidentError("lon must be between -180 and 180")
        if not (math.isfinite(self.reported_at) and self.reported_at >= 0):
            raise InvalidIncidentError("reported_at must be zero or more seconds")

    def effective_priority(self, now: float, ageing_rate: float) -> float:
        """Return severity plus a bonus for waiting (higher is more urgent).

        ``ageing_rate`` is the number of priority points gained per simulated
        second. Ageing prevents starvation: a minor incident that waits long
        enough eventually outranks a new serious one.
        """
        if ageing_rate < 0:
            raise ValueError("ageing_rate must not be negative")
        waiting_time = max(0.0, now - self.reported_at)
        return self.severity + ageing_rate * waiting_time

    def __lt__(self, other: object) -> bool:
        """Return True if this incident should be served before ``other``.

        heapq is a min-heap: it pops the "smallest" item first. So "less than"
        here means higher severity, then earlier report, then lower id.
        """
        if not isinstance(other, Incident):
            return NotImplemented
        mine = (-self.severity, self.reported_at, self.id)
        theirs = (-other.severity, other.reported_at, other.id)
        return mine < theirs


@dataclass
class Station:
    """A hospital, fire station or police station and the ids of its units."""

    id: int
    name: str
    kind: StationKind
    node_id: int
    # default_factory gives every station its own list instead of a shared one.
    unit_ids: list[int] = field(default_factory=list)

    def add_unit(self, unit_id: int) -> None:
        """Add a unit to this station; the same unit cannot be added twice."""
        if unit_id in self.unit_ids:
            raise ValueError(f"unit {unit_id} already belongs to station {self.name}")
        self.unit_ids.append(unit_id)
