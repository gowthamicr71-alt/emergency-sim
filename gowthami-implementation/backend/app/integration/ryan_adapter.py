# backend/app/integration/ryan_adapter.py   (owner: Gowthami)
"""Connect Gowthami's ETA model and trip log to Ryan's SimulationEngine.

Ryan's engine (core/, sim/) is not in this repository. Nothing here imports it: the adapters
use only the attributes Ryan's objects expose (unit_type, speed_factor(), total_time_s,
edges, u, v, key, base_time_s, congestion_factor(), reported_at, and so on), so the module
loads without his code. Tests that need his code are in tests/test_ryan_integration.py.

Two adapters:

* RyanEtaPredictor  matches Ryan's EtaPredictor hook: (unit, incident, route) -> seconds.
* TripLogRecorder   matches Ryan's DispatchRecorder protocol and keeps one row per dispatch.

Known gaps (see docs/INTEGRATION_NOTES.md):
* Ryan's hook gets no clock, so `hour` and `is_weekend` come from the incident's report time.
* Ryan's graph has no traffic signals, so `n_signals` is always 0.
* The saved model was trained on the fake engine. Its predictions are not evidence about Ryan's map.
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping

from app.ml.predict import predict_eta

# Ryan's UnitType names -> the codes used by the trained model (VEHICLE_CLASSES keys).
UNIT_TYPE_CODES: Mapping[str, str] = {
    "AMBULANCE": "ambulance",
    "FIRE_ENGINE": "fire_engine",
    "POLICE_CAR": "patrol_car",
}

SECONDS_PER_HOUR = 3600.0
SECONDS_PER_DAY = 86400.0


class AdapterError(ValueError):
    """Ryan's object does not have what the adapter needs."""


def unit_code(unit: Any) -> str:
    """Return the model's unit-type code for one of Ryan's units."""
    name = getattr(getattr(unit, "unit_type", None), "value", None)
    try:
        return UNIT_TYPE_CODES[name]
    except KeyError:
        raise AdapterError(f"no model code for unit type {name!r}") from None


def _edge_lengths(graph: Any) -> dict[tuple[int, int, int], float]:
    """Index every road's length by (u, v, key). Built once; a closed road is missing."""
    lengths: dict[tuple[int, int, int], float] = {}
    for node in graph.node_ids():
        for edge in graph.neighbours(node):
            lengths[(edge.u, edge.v, edge.key)] = edge.length_m
    return lengths


@dataclass
class RyanEtaPredictor:
    """ETA hook for Ryan's SmartStrategy: returns the model's predicted seconds for a unit to reach an incident.

    ``graph`` is Ryan's RoadGraph (for road lengths); ``traffic`` is his TrafficModel (for congestion).
    If anything is missing or the model is absent, it returns Ryan's own estimate
    (route.total_time_s * unit.speed_factor()), so the simulation never stops on a prediction error.
    """

    graph: Any
    traffic: Any = None
    predict: Callable[[Mapping[str, Any]], float] = predict_eta
    fallbacks: int = field(default=0, init=False)
    _lengths: dict[tuple[int, int, int], float] = field(default_factory=dict, init=False, repr=False)

    def __post_init__(self) -> None:
        self._lengths = _edge_lengths(self.graph)

    def __call__(self, unit: Any, incident: Any, route: Any) -> float:
        fallback = route.total_time_s * unit.speed_factor()
        try:
            row = self.features(unit, incident, route)
            eta = float(self.predict(row))
        except (AdapterError, KeyError, TypeError, ValueError, AttributeError, OSError, ImportError):
            # OSError/ImportError: the model file or its libraries could not load (e.g. a Windows
            # long-path DLL error). The simulation must keep running, so use Ryan's estimate.
            self.fallbacks += 1
            return fallback
        if not math.isfinite(eta) or eta <= 0:
            self.fallbacks += 1
            return fallback
        return eta

    def features(self, unit: Any, incident: Any, route: Any) -> dict[str, Any]:
        """Build the feature row that make_features() expects, from Ryan's objects."""
        edges = list(route.edges)
        if not edges:
            raise AdapterError("route has no roads")
        try:
            length_m = sum(self._lengths[(e.u, e.v, e.key)] for e in edges)
        except KeyError as exc:
            raise AdapterError(f"road {exc.args[0]} is not in the graph") from None
        if self.traffic is not None:
            factors = [float(self.traffic.congestion_factor(e)) for e in edges]
            mean_congestion = sum(factors) / len(factors)
        else:
            mean_congestion = 1.0
        reported = float(incident.reported_at)
        return {
            "route_km": length_m / 1000.0,
            "n_junctions": float(len(edges)),
            "hour": (reported % SECONDS_PER_DAY) / SECONDS_PER_HOUR,
            # Assumes simulation day 0 is a Monday; Ryan's clock does not say which weekday it is.
            "is_weekend": 1.0 if int(reported // SECONDS_PER_DAY) % 7 in (5, 6) else 0.0,
            "mean_congestion": mean_congestion,
            "n_signals": 0.0,
            "astar_eta_s": float(route.total_time_s),
            "unit_type": unit_code(unit),
        }


TRIP_COLUMNS: tuple[str, ...] = (
    "incident_id", "incident_type", "severity", "unit_id", "unit_type", "incident_node",
    "reported_at", "assigned_at", "planned_drive_s", "arrived_at", "completed_at",
    "response_time_s",
)


@dataclass
class TripLogRecorder:
    """Receives Ryan's dispatch events and keeps one row per dispatch, ready to write as CSV.

    Rows are filled as the events arrive: dispatched, then arrived, then completed.
    Units that return home are counted, so a run can report how many went back to base.
    """

    rows: dict[int, dict[str, Any]] = field(default_factory=dict)
    homecoming_count: int = 0

    def dispatched(self, record: Any) -> None:
        self.rows[record.incident_id] = {
            "incident_id": record.incident_id,
            "incident_type": getattr(record.incident_type, "value", record.incident_type),
            "severity": record.severity,
            "unit_id": record.unit_id,
            "unit_type": "",  # filled in from the unit when known; see note in docs
            # Ryan's canonical engine (980e6d6) has no incident_node on DispatchRecord.
            "incident_node": getattr(record, "incident_node", None),
            "reported_at": record.reported_at,
            "assigned_at": record.assigned_at,
            "planned_drive_s": record.planned_drive_s,
            "arrived_at": None,
            "completed_at": None,
            "response_time_s": None,
        }

    def arrived(self, record: Any) -> None:
        row = self.rows.get(record.incident_id)
        if row is not None:
            row["arrived_at"] = record.arrived_at
            row["response_time_s"] = record.response_time_s

    def completed(self, record: Any) -> None:
        row = self.rows.get(record.incident_id)
        if row is not None:
            row["completed_at"] = record.completed_at

    def returned_home(self, unit_id: int, node_id: int) -> None:
        self.homecoming_count += 1

    def write_csv(self, path: Path) -> int:
        """Write the finished rows (arrived dispatches) and return how many were written."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        done = [r for r in self.rows.values() if r["arrived_at"] is not None]
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=TRIP_COLUMNS)
            writer.writeheader()
            writer.writerows(done)
        return len(done)
