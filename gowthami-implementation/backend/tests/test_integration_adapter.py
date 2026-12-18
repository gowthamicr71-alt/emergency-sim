# Adapter tests that need no code from Ryan: they use small stand-in objects with his attribute names.
import csv
from dataclasses import dataclass, field
from enum import Enum

import pytest

from app.integration import ryan_adapter as ra
from app.ml.predict import FEATURE_COLUMNS


class FakeUnitType(Enum):
    AMBULANCE = "AMBULANCE"
    FIRE_ENGINE = "FIRE_ENGINE"
    POLICE_CAR = "POLICE_CAR"


@dataclass
class FakeEdge:
    u: int
    v: int
    key: int
    length_m: float
    base_time_s: float


@dataclass
class FakeRoute:
    edges: list
    total_time_s: float


@dataclass
class FakeUnit:
    unit_type: FakeUnitType
    speed: float = 0.75

    def speed_factor(self):
        return self.speed


@dataclass
class FakeIncident:
    reported_at: float


@dataclass
class FakeGraph:
    edges: dict = field(default_factory=dict)

    def node_ids(self):
        return sorted({n for (u, v, _) in self.edges for n in (u, v)})

    def neighbours(self, node):
        return [e for (u, v, k), e in self.edges.items() if u == node]


def _graph_and_route():
    e1 = FakeEdge(1, 2, 0, 500.0, 40.0)
    e2 = FakeEdge(2, 3, 0, 1500.0, 90.0)
    graph = FakeGraph({(1, 2, 0): e1, (2, 3, 0): e2})
    return graph, FakeRoute([e1, e2], 130.0)


def test_unit_codes_map_to_model_codes():
    assert ra.unit_code(FakeUnit(FakeUnitType.AMBULANCE)) == "ambulance"
    assert ra.unit_code(FakeUnit(FakeUnitType.FIRE_ENGINE)) == "fire_engine"
    assert ra.unit_code(FakeUnit(FakeUnitType.POLICE_CAR)) == "patrol_car"


def test_unknown_unit_type_is_rejected():
    class Other:
        value = "HELICOPTER"
    with pytest.raises(ra.AdapterError):
        ra.unit_code(FakeUnit(Other()))


def test_features_cover_every_model_column():
    graph, route = _graph_and_route()
    hook = ra.RyanEtaPredictor(graph=graph)
    row = hook.features(FakeUnit(FakeUnitType.AMBULANCE), FakeIncident(reported_at=8 * 3600 + 60), route)
    assert row["route_km"] == pytest.approx(2.0)
    assert row["n_junctions"] == 2.0
    assert row["hour"] == pytest.approx(8 + 1 / 60)
    assert row["is_weekend"] == 0.0
    assert row["mean_congestion"] == 1.0
    assert row["astar_eta_s"] == 130.0
    from app.ml.predict import make_features
    assert len(make_features(row)) == len(FEATURE_COLUMNS)


def test_weekend_flag_uses_day_index():
    graph, route = _graph_and_route()
    hook = ra.RyanEtaPredictor(graph=graph)
    saturday = 5 * 86400 + 3600.0
    assert hook.features(FakeUnit(FakeUnitType.AMBULANCE), FakeIncident(saturday), route)["is_weekend"] == 1.0


def test_hook_falls_back_to_ryan_estimate_on_bad_input():
    graph, route = _graph_and_route()
    hook = ra.RyanEtaPredictor(graph=graph, predict=lambda row: float("nan"))
    unit = FakeUnit(FakeUnitType.FIRE_ENGINE, speed=0.75)
    assert hook(unit, FakeIncident(3600.0), route) == pytest.approx(130.0 * 0.75)
    assert hook.fallbacks == 1


def test_hook_uses_model_prediction_when_finite():
    graph, route = _graph_and_route()
    hook = ra.RyanEtaPredictor(graph=graph, predict=lambda row: 99.0)
    assert hook(FakeUnit(FakeUnitType.POLICE_CAR), FakeIncident(0.0), route) == 99.0
    assert hook.fallbacks == 0


def test_route_on_unknown_road_falls_back():
    graph, _ = _graph_and_route()
    bad = FakeRoute([FakeEdge(9, 9, 0, 1.0, 1.0)], 1.0)
    hook = ra.RyanEtaPredictor(graph=graph)
    assert hook(FakeUnit(FakeUnitType.AMBULANCE, speed=1.0), FakeIncident(0.0), bad) == 1.0
    assert hook.fallbacks == 1


@dataclass
class FakeRecord:
    incident_id: int
    incident_type: object = None
    severity: int = 3
    unit_id: int = 1
    incident_node: int = 5
    reported_at: float = 100.0
    assigned_at: float = 110.0
    planned_drive_s: float = 60.0
    arrived_at: float | None = None
    completed_at: float | None = None

    @property
    def response_time_s(self):
        return None if self.arrived_at is None else self.arrived_at - self.reported_at


def test_trip_log_writes_only_arrived_dispatches(tmp_path):
    rec = ra.TripLogRecorder()
    done = FakeRecord(1)
    pending = FakeRecord(2)
    rec.dispatched(done)
    rec.dispatched(pending)
    done.arrived_at = 170.0
    rec.arrived(done)
    done.completed_at = 900.0
    rec.completed(done)
    rec.returned_home(1, 5)
    out = tmp_path / "trips.csv"
    assert rec.write_csv(out) == 1
    with out.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert [r["incident_id"] for r in rows] == ["1"]
    assert float(rows[0]["response_time_s"]) == 70.0
    assert rec.homecoming_count == 1
