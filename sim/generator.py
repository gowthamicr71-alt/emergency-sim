"""Random but repeatable emergencies: a seeded Poisson process.

Arrivals: incidents arrive as a Poisson process whose rate is higher in rush
hour. The gaps between arrivals of a Poisson process are exponentially
distributed, so we draw exponential gaps. Because the rate changes during the
day we use "thinning": draw gaps at the highest rate, then keep each candidate
time t with probability rate(t) / highest rate. This gives exactly the
changing-rate Poisson process.

Repeatability: one seed creates two independent random streams, one for
arrivals and one for service times. The same seed always gives the same
incidents, whatever the tick length and however many service times are drawn.

Thread safety: only the simulation clock thread may call this object.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field

import numpy as np

from core.incident import MAX_SEVERITY, Incident, IncidentType
from sim.road_graph import RoadGraph
from sim.traffic import DEFAULT_PEAK_HOURS, SECONDS_PER_HOUR, check_peak_hours, is_peak

# Spread of service times (log-normal sigma). 0.5 means most jobs take between
# about half and about twice the mean time.
SERVICE_TIME_SIGMA = 0.5


def _default_type_probabilities() -> dict[IncidentType, float]:
    return {
        IncidentType.MEDICAL: 0.45,
        IncidentType.TRAFFIC_ACCIDENT: 0.25,
        IncidentType.FIRE: 0.10,
        IncidentType.CRIME: 0.20,
    }


def _default_severity_probabilities() -> dict[IncidentType, tuple[float, ...]]:
    # Probability of severity 1, 2, 3, 4, 5 for each type.
    return {
        IncidentType.MEDICAL: (0.15, 0.25, 0.30, 0.20, 0.10),
        IncidentType.TRAFFIC_ACCIDENT: (0.20, 0.30, 0.25, 0.15, 0.10),
        IncidentType.FIRE: (0.05, 0.15, 0.30, 0.30, 0.20),
        IncidentType.CRIME: (0.25, 0.30, 0.25, 0.15, 0.05),
    }


def _default_mean_service_minutes() -> dict[IncidentType, float]:
    return {
        IncidentType.MEDICAL: 20.0,
        IncidentType.TRAFFIC_ACCIDENT: 25.0,
        IncidentType.FIRE: 45.0,
        IncidentType.CRIME: 30.0,
    }


def _check_table(name: str, probabilities: tuple[float, ...] | list[float]) -> None:
    """Raise ValueError unless all values are >= 0, finite and add up to 1."""
    if not all(math.isfinite(p) and p >= 0.0 for p in probabilities):
        raise ValueError(f"{name}: probabilities must be finite and not negative")
    if not math.isclose(sum(probabilities), 1.0, abs_tol=1e-9):
        raise ValueError(f"{name}: probabilities must add up to 1")


@dataclass(frozen=True)
class GeneratorConfig:
    """Settings of the incident generator; all have sensible defaults."""

    base_rate_per_hour: float = 4.0
    peak_rate_per_hour: float = 8.0
    peak_hours: tuple[tuple[float, float], ...] = DEFAULT_PEAK_HOURS
    type_probabilities: Mapping[IncidentType, float] = field(
        default_factory=_default_type_probabilities
    )
    severity_probabilities: Mapping[IncidentType, tuple[float, ...]] = field(
        default_factory=_default_severity_probabilities
    )
    mean_service_minutes: Mapping[IncidentType, float] = field(
        default_factory=_default_mean_service_minutes
    )

    def __post_init__(self) -> None:
        """Reject impossible settings."""
        for rate in (self.base_rate_per_hour, self.peak_rate_per_hour):
            if not (math.isfinite(rate) and rate >= 0.0):
                raise ValueError("rates must be finite and not negative")
        if self.highest_rate_per_hour == 0.0:
            raise ValueError("at least one rate must be above zero")
        check_peak_hours(self.peak_hours)
        every_type = set(IncidentType)
        tables = (self.type_probabilities, self.severity_probabilities, self.mean_service_minutes)
        if any(set(table) != every_type for table in tables):
            raise ValueError("every table needs exactly one entry per incident type")
        _check_table("type_probabilities", list(self.type_probabilities.values()))
        for kind, severities in self.severity_probabilities.items():
            if len(severities) != MAX_SEVERITY:
                raise ValueError(f"{kind.value}: give one probability per severity 1 to 5")
            _check_table(f"severity_probabilities[{kind.value}]", severities)
        for minutes in self.mean_service_minutes.values():
            if not (math.isfinite(minutes) and minutes > 0.0):
                raise ValueError("mean service times must be positive")

    @property
    def highest_rate_per_hour(self) -> float:
        """The larger of the two rates (used for thinning)."""
        return max(self.base_rate_per_hour, self.peak_rate_per_hour)


class IncidentGenerator:
    """Produces the stream of simulated incidents for one run."""

    def __init__(
        self,
        graph: RoadGraph,
        seed: int,
        config: GeneratorConfig | None = None,
        node_weights: Mapping[int, float] | None = None,
        next_id: Callable[[], int] | None = None,
    ) -> None:
        """Prepare a generator.

        ``node_weights`` makes some places more likely (a missing node has
        weight 0); without it every junction is equally likely. ``next_id``
        hands out incident ids; it defaults to 1, 2, 3, ...
        """
        self._graph = graph
        self.config = config or GeneratorConfig()
        self._nodes, self._node_probabilities = _location_table(graph, node_weights)
        self._next_id = next_id or itertools.count(1).__next__
        arrivals_seed, service_seed = np.random.SeedSequence(seed).spawn(2)
        self._rng = np.random.default_rng(arrivals_seed)
        self._service_rng = np.random.default_rng(service_seed)
        self._types = list(self.config.type_probabilities)
        self._type_probabilities = list(self.config.type_probabilities.values())
        self._generated_until = 0.0
        self._next_candidate_s = self._exponential_gap()

    def generate_until(self, until_s: float) -> list[Incident]:
        """Return every incident reported before simulation time ``until_s``."""
        if until_s < self._generated_until:
            raise ValueError("simulation time cannot go backwards")
        self._generated_until = until_s
        incidents: list[Incident] = []
        while self._next_candidate_s < until_s:
            time_s = self._next_candidate_s
            keep_probability = self._rate_per_hour(time_s) / self.config.highest_rate_per_hour
            if self._rng.random() < keep_probability:
                incidents.append(self._make_incident(time_s))
            self._next_candidate_s = time_s + self._exponential_gap()
        return incidents

    def service_time_s(self, incident: Incident) -> float:
        """Draw how many seconds a unit spends on scene (log-normal distribution).

        A log-normal value with parameters mu and sigma has mean
        exp(mu + sigma^2 / 2), so we choose mu to give the configured mean.
        """
        mean_s = self.config.mean_service_minutes[incident.type] * 60.0
        mu = math.log(mean_s) - SERVICE_TIME_SIGMA**2 / 2
        return float(self._service_rng.lognormal(mu, SERVICE_TIME_SIGMA))

    def _rate_per_hour(self, time_s: float) -> float:
        """Arrival rate at ``time_s``."""
        if is_peak(time_s, self.config.peak_hours):
            return self.config.peak_rate_per_hour
        return self.config.base_rate_per_hour

    def _exponential_gap(self) -> float:
        """Draw the time to the next candidate arrival at the highest rate."""
        mean_gap_s = SECONDS_PER_HOUR / self.config.highest_rate_per_hour
        return float(self._rng.exponential(mean_gap_s))

    def _make_incident(self, time_s: float) -> Incident:
        """Draw type, severity and place of one incident."""
        kind = self._types[int(self._rng.choice(len(self._types), p=self._type_probabilities))]
        severity_table = self.config.severity_probabilities[kind]
        severity = int(self._rng.choice(MAX_SEVERITY, p=severity_table)) + 1
        node = self._nodes[int(self._rng.choice(len(self._nodes), p=self._node_probabilities))]
        lat, lon = self._graph.position(node)
        return Incident(
            id=self._next_id(),
            type=kind,
            severity=severity,
            node_id=node,
            lat=lat,
            lon=lon,
            reported_at=time_s,
        )


def _location_table(
    graph: RoadGraph, node_weights: Mapping[int, float] | None
) -> tuple[list[int], list[float]]:
    """Return the nodes and the probability of an incident at each one."""
    nodes = graph.node_ids()
    if node_weights is None:
        weights = [1.0] * len(nodes)
    else:
        unknown = set(node_weights) - set(nodes)
        if unknown:
            raise ValueError(f"weights given for unknown nodes {sorted(unknown)}")
        weights = [node_weights.get(node, 0.0) for node in nodes]
    if not all(math.isfinite(w) and w >= 0.0 for w in weights) or sum(weights) <= 0.0:
        raise ValueError("node weights must be finite, not negative, and not all zero")
    total = sum(weights)
    return nodes, [w / total for w in weights]
