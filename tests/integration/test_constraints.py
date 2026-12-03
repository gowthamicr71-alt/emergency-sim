"""The database itself rejects bad rows, and the trigger and view work."""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from db import models

pytestmark = pytest.mark.postgres


def add(sessions: sessionmaker[Session], *rows: Any) -> None:
    """Insert rows in one transaction (commits, so constraints are checked)."""
    with sessions.begin() as session:
        session.add_all(rows)


def type_id(sessions: sessionmaker[Session], table: Any, code: str) -> int:
    with sessions() as session:
        return int(session.execute(select(table.id).where(table.code == code)).scalar_one())


def base_rows(sessions: sessionmaker[Session]) -> dict[str, int]:
    """A station, an ambulance, a run and an open incident; returns their ids."""
    ambulance = type_id(sessions, models.UnitType, "AMBULANCE")
    medical = type_id(sessions, models.IncidentType, "MEDICAL")
    with sessions.begin() as session:
        station = models.Station(name="H1", kind="HOSPITAL", node_id=1, lat=12.9, lon=77.48)
        session.add(station)
        session.flush()
        unit = models.Unit(
            call_sign="AMB-1", unit_type_id=ambulance, station_id=station.id, current_node=1
        )
        run = models.SimRun(seed=1, strategy="SMART", policy="FCFS", sim_hours=1.0)
        session.add_all([unit, run])
        session.flush()
        incident = models.Incident(
            id=100,
            run_id=run.id,
            incident_type_id=medical,
            severity=3,
            node_id=1,
            lat=12.9,
            lon=77.48,
            reported_at=10.0,
        )
        session.add(incident)
        session.flush()
        return {
            "station": station.id,
            "unit": unit.id,
            "run": run.id,
            "incident": incident.id,
            "medical": medical,
            "ambulance": ambulance,
        }


def incident_row(ids: dict[str, int], **changes: Any) -> models.Incident:
    fields: dict[str, Any] = {
        "id": 200,
        "run_id": ids["run"],
        "incident_type_id": ids["medical"],
        "severity": 3,
        "node_id": 1,
        "lat": 12.9,
        "lon": 77.48,
        "reported_at": 5.0,
    }
    fields.update(changes)
    return models.Incident(**fields)


@pytest.mark.parametrize(
    "changes",
    [
        {"severity": 0},
        {"severity": 6},
        {"lat": 90.5},
        {"lon": -181.0},
        {"reported_at": -1.0},
        {"status": "LOST"},
        {"incident_type_id": 999},
        {"run_id": 999},
    ],
)
def test_bad_incident_is_rejected(sessions: sessionmaker[Session], changes: dict[str, Any]) -> None:
    ids = base_rows(sessions)
    with pytest.raises(IntegrityError):
        add(sessions, incident_row(ids, **changes))


@pytest.mark.parametrize(
    "row",
    [
        lambda ids: models.AppUser(username="ab", password_hash="x", role="ADMIN"),
        lambda ids: models.AppUser(username="ravi", password_hash="x", role="ROOT"),
        lambda ids: models.Station(name="S", kind="SCHOOL", node_id=1, lat=12.9, lon=77.4),
        lambda ids: models.Unit(
            call_sign="X-1",
            unit_type_id=ids["ambulance"],
            station_id=ids["station"],
            current_node=1,
            status="PARKED",
        ),
        lambda ids: models.SimRun(seed=1, strategy="RANDOM", policy="FCFS", sim_hours=1.0),
        lambda ids: models.SimRun(seed=1, strategy="SMART", policy="LIFO", sim_hours=1.0),
        lambda ids: models.SimRun(seed=1, strategy="SMART", policy="FCFS", sim_hours=0.0),
        lambda ids: models.Dispatch(
            incident_id=ids["incident"],
            unit_id=ids["unit"],
            assigned_at=50.0,
            arrived_at=40.0,
            route_time_s=10.0,
        ),
        lambda ids: models.Dispatch(
            incident_id=ids["incident"],
            unit_id=ids["unit"],
            assigned_at=50.0,
            arrived_at=60.0,
            completed_at=55.0,
            route_time_s=10.0,
        ),
        lambda ids: models.Dispatch(
            incident_id=ids["incident"], unit_id=ids["unit"], assigned_at=5.0, route_time_s=-1.0
        ),
        lambda ids: models.RequestLog(
            method="GET", endpoint="/x", status_code=99, response_ms=1.0, client_ip="1.2.3.4"
        ),
        lambda ids: models.RequestLog(
            method="HACK", endpoint="/x", status_code=200, response_ms=1.0, client_ip="1.2.3.4"
        ),
        lambda ids: models.RequestLog(
            method="GET", endpoint="/x", status_code=200, response_ms=-1.0, client_ip="1.2.3.4"
        ),
    ],
    ids=[
        "short username",
        "unknown role",
        "unknown station kind",
        "unknown unit status",
        "unknown strategy",
        "unknown policy",
        "zero hours",
        "arrived before assigned",
        "completed before arrived",
        "negative route time",
        "bad status code",
        "bad method",
        "negative response time",
    ],
)
def test_bad_row_is_rejected(sessions: sessionmaker[Session], row: Any) -> None:
    ids = base_rows(sessions)
    with pytest.raises(IntegrityError):
        add(sessions, row(ids))


def test_usernames_and_call_signs_are_unique(sessions: sessionmaker[Session]) -> None:
    ids = base_rows(sessions)
    add(sessions, models.AppUser(username="ravi", password_hash="x", role="ADMIN"))
    with pytest.raises(IntegrityError):
        add(sessions, models.AppUser(username="ravi", password_hash="y", role="DISPATCHER"))
    with pytest.raises(IntegrityError):
        add(
            sessions,
            models.Unit(
                call_sign="AMB-1",
                unit_type_id=ids["ambulance"],
                station_id=ids["station"],
                current_node=2,
            ),
        )


def test_station_with_units_cannot_be_deleted(sessions: sessionmaker[Session]) -> None:
    """ON DELETE RESTRICT: removing the station would leave its units homeless."""
    ids = base_rows(sessions)
    with pytest.raises(IntegrityError), sessions.begin() as session:
        session.delete(session.get(models.Station, ids["station"]))


def test_trigger_marks_the_unit_busy(sessions: sessionmaker[Session]) -> None:
    ids = base_rows(sessions)
    add(
        sessions,
        models.Dispatch(
            incident_id=ids["incident"], unit_id=ids["unit"], assigned_at=20.0, route_time_s=90.0
        ),
    )
    with sessions() as session:
        assert session.get(models.Unit, ids["unit"]).status == "EN_ROUTE"  # type: ignore[union-attr]


def test_a_unit_can_have_only_one_open_dispatch(sessions: sessionmaker[Session]) -> None:
    """The partial unique index stops double assignment inside the database too."""
    ids = base_rows(sessions)
    add(sessions, incident_row(ids))
    first = models.Dispatch(
        incident_id=ids["incident"], unit_id=ids["unit"], assigned_at=20.0, route_time_s=90.0
    )
    add(sessions, first)
    with pytest.raises(IntegrityError):
        add(
            sessions,
            models.Dispatch(
                incident_id=200, unit_id=ids["unit"], assigned_at=21.0, route_time_s=9.0
            ),
        )
    with sessions.begin() as session:
        row = session.get(models.Dispatch, first.id)
        assert row is not None
        row.arrived_at, row.completed_at = 100.0, 400.0
    add(
        sessions,
        models.Dispatch(incident_id=200, unit_id=ids["unit"], assigned_at=401.0, route_time_s=9.0),
    )


def test_an_incident_has_at_most_one_dispatch(sessions: sessionmaker[Session]) -> None:
    ids = base_rows(sessions)
    with sessions.begin() as session:
        session.add(
            models.Unit(
                call_sign="AMB-2",
                unit_type_id=ids["ambulance"],
                station_id=ids["station"],
                current_node=1,
            )
        )
    add(
        sessions,
        models.Dispatch(
            incident_id=ids["incident"], unit_id=ids["unit"], assigned_at=20.0, route_time_s=9.0
        ),
    )
    with pytest.raises(IntegrityError):
        add(
            sessions,
            models.Dispatch(
                incident_id=ids["incident"],
                unit_id=ids["unit"] + 1,
                assigned_at=21.0,
                route_time_s=9.0,
            ),
        )
