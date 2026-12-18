"""Vehicles follow idle -> en_route -> on_scene -> returning -> idle, and nothing else."""
import pytest

from app.sim.entities import (Ambulance, FireEngine, Incident, InvalidRouteError,
                              InvalidTransitionError, PoliceCar, Station, Vehicle, make_vehicle)


def test_vehicle_is_abstract():
    with pytest.raises(TypeError):
        Vehicle(1, 10)


@pytest.mark.parametrize("cls,utype,factor", [
    (Ambulance, "ambulance", 0.75), (FireEngine, "fire_engine", 0.80),
    (PoliceCar, "patrol_car", 0.70)])
def test_subclass_types_and_speed_factors(cls, utype, factor):
    v = cls(1, 10)
    assert v.unit_type == utype
    assert v.speed_factor == factor
    assert v.status == "idle" and v.is_free()


def test_factory_builds_right_class_and_rejects_unknown():
    assert isinstance(make_vehicle("ambulance", 1, 5), Ambulance)
    assert isinstance(make_vehicle("fire_engine", 2, 5), FireEngine)
    assert isinstance(make_vehicle("patrol_car", 3, 5), PoliceCar)
    with pytest.raises(ValueError, match="unknown unit type"):
        make_vehicle("helicopter", 4, 5)


def test_full_lifecycle():
    v = Ambulance(1, 10)
    v.assign(7, [10, 11, 12])
    assert (v.status, v.incident_id, v.path, v.path_index) == ("en_route", 7, [10, 11, 12], 0)
    assert not v.is_free()
    v.current_node = 12
    v.arrive()
    assert v.status == "on_scene"
    v.start_return([12, 11, 10])
    assert v.status == "returning" and v.incident_id is None
    v.finish_return()
    assert (v.status, v.current_node, v.path, v.incident_id) == ("idle", 10, [], None)
    assert v.is_free()


@pytest.mark.parametrize("action", ["arrive", "finish_return"])
def test_idle_unit_cannot_skip_ahead(action):
    v = Ambulance(1, 10)
    with pytest.raises(InvalidTransitionError):
        getattr(v, action)()
    assert v.status == "idle"


def test_idle_unit_cannot_start_return():
    with pytest.raises(InvalidTransitionError):
        Ambulance(1, 10).start_return([10])


def test_cannot_assign_twice():
    v = PoliceCar(1, 10)
    v.assign(1, [10, 11])
    with pytest.raises(InvalidTransitionError):
        v.assign(2, [10, 11])
    assert v.incident_id == 1


def test_cannot_return_before_arriving():
    v = FireEngine(1, 10)
    v.assign(1, [10, 11])
    with pytest.raises(InvalidTransitionError):
        v.start_return([10])


@pytest.mark.parametrize("path,msg", [
    ([], "at least one node"),
    ([11, 12], "starts at node 11"),
    ("10,11", "list of node ids"),
    ([10, "11"], "must be an int"),
    ([10, True], "must be an int"),
    (None, "list of node ids"),
])
def test_bad_routes_are_rejected_and_state_is_unchanged(path, msg):
    v = Ambulance(1, 10)
    with pytest.raises(InvalidRouteError, match=msg):
        v.assign(5, path)
    assert (v.status, v.incident_id, v.path) == ("idle", None, [])


def test_return_route_must_end_at_home():
    v = Ambulance(1, 10)
    v.assign(1, [10, 11])
    v.current_node = 11
    v.arrive()
    with pytest.raises(InvalidRouteError, match="expected 10"):
        v.start_return([11, 12])
    assert v.status == "on_scene"


def test_route_errors_are_value_errors():
    assert issubclass(InvalidRouteError, ValueError)
    assert issubclass(InvalidTransitionError, ValueError)


def test_status_is_read_only():
    v = Ambulance(1, 10)
    with pytest.raises(AttributeError):
        v.status = "en_route"


def _incident(**kw):
    base = dict(incident_id=1, type_name="cardiac", required_unit_type="ambulance",
                severity=5, node_id=3, lat=12.93, lon=77.58, reported_at=0.0)
    base.update(kw)
    return Incident(**base)


def test_incident_defaults_and_validation():
    inc = _incident()
    assert inc.status == "waiting" and inc.assigned_at is None
    with pytest.raises(ValueError):
        _incident(severity=0)
    with pytest.raises(ValueError):
        _incident(severity=6)
    with pytest.raises(ValueError):
        _incident(required_unit_type="tank")
    with pytest.raises(ValueError):
        _incident(status="lost")
    with pytest.raises(ValueError):
        _incident(lat=120.0)


def test_station_validation_and_unit_type():
    assert Station(1, "H", "hospital", 12.9, 77.5, 3).unit_type == "ambulance"
    assert Station(2, "F", "fire", 12.9, 77.5, 3).unit_type == "fire_engine"
    assert Station(3, "P", "police", 12.9, 77.5, 3).unit_type == "patrol_car"
    with pytest.raises(ValueError):
        Station(4, "X", "school", 12.9, 77.5, 3)
    with pytest.raises(ValueError):
        Station(5, "X", "police", 12.9, 277.5, 3)
