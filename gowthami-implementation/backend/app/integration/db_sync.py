# backend/app/integration/db_sync.py   (owner: Gowthami)
"""Write Ryan's real engine events to PostgreSQL, through Gowthami's CRUD functions.

    sink = DbSink.start(engine, graph, strategy="smart", seed=1, sim_hours=2, rate_per_hour=6)
    ... engine.tick(...) ...
    sink.finish()

What is written, and when (all simulation seconds):
  * sim_run         one row when the sink starts; finished_at when finish() is called
  * incident        when Ryan's engine reports it (status OPEN); the engine's incident id maps to
                    the database id, so repeated runs never clash
  * dispatch        when a unit is assigned (the database trigger marks the unit EN_ROUTE and the
                    incident DISPATCHED); arrival and completion update the same row
  * unit status     through the trigger and the CRUD functions; returned_home sets the unit IDLE

Units are matched by call sign (seeded from data/stations.csv in the same order as Ryan's fleet),
so engine unit N is the database unit whose call sign ends in -NN. Nothing is generated here: every
row is an event Ryan's engine produced.

The recorder is attached to the engine's own recorder hook (Ryan's DispatchRecorder protocol);
incident reports are captured by wrapping the engine's report method on that instance only.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select

from app.db import crud
from app.db.models import Unit
from app.db.session import session_scope

# Ryan's IncidentType value -> the name the CRUD layer maps to Ryan's code.
RYAN_TO_CRUD_INCIDENT = {"MEDICAL": "cardiac", "TRAFFIC_ACCIDENT": "accident",
                         "FIRE": "fire", "CRIME": "crime"}


class DbSinkError(RuntimeError):
    """The database does not have the units or incident types the engine needs."""


def unit_ids_by_call_sign_number() -> dict[int, int]:
    """Engine unit number (the NN in call sign 'XXX-NN') -> database unit id."""
    out: dict[int, int] = {}
    with session_scope() as s:
        for uid, call_sign in s.execute(select(Unit.id, Unit.call_sign)).all():
            number = int(call_sign.rsplit("-", 1)[1])
            out[number] = int(uid)
    if not out:
        raise DbSinkError("no units in the database; run the seed (app.db.seed) first")
    return out


class DbSink:
    """Ryan's DispatchRecorder backed by the database, plus the report hook for incidents."""

    def __init__(self, run_id: int, unit_db_ids: dict[int, int]) -> None:
        self.run_id = run_id
        self.unit_db_ids = unit_db_ids
        self.incident_db_ids: dict[int, int] = {}     # engine incident id -> database id
        self.dispatch_db_ids: dict[int, int] = {}     # engine incident id -> dispatch id
        self.counts = {"incidents": 0, "dispatches": 0, "arrivals": 0, "completions": 0, "returns": 0}
        self._engine: Any = None
        self._orig_report: Any = None

    @classmethod
    def start(cls, engine: Any, *, strategy: str, seed: int, sim_hours: float, policy: str = "fcfs",
              rate_per_hour: float | None = None) -> "DbSink":
        """Create the sim_run row and attach to the engine. Call before the first tick."""
        unit_ids = unit_ids_by_call_sign_number()
        run_id = crud.create_run(strategy, seed, sim_hours, policy=policy, rate_per_hour=rate_per_hour)
        sink = cls(run_id, unit_ids)
        sink._attach(engine)
        return sink

    def _attach(self, engine: Any) -> None:
        self._engine = engine
        # Ryan's archive engine takes incidents through engine.report(); his canonical engine
        # (commit 980e6d6) has no such method and passes each incident to its DispatchManager's
        # report() inside tick(). Wrap whichever exists, on this instance only.
        self._report_owner = engine if hasattr(engine, "report") else engine._manager
        self._orig_report = self._report_owner.report
        sink = self

        def report_and_store(incident: Any) -> int:
            engine_id = self._orig_report(incident)
            sink._store_incident(incident, engine_id)
            return engine_id

        self._report_owner.report = report_and_store   # instance attribute: only this object
        # Ryan's engine reads its recorder from self._recorder; attach ours.
        engine._recorder = self
        # The canonical engine does not call returned_home; read returns from its snapshots.
        from app.integration.ryan_runner import watch_returns
        if not hasattr(engine, "report"):
            watch_returns(engine)

    def _store_incident(self, incident: Any, engine_id: int) -> None:
        name = RYAN_TO_CRUD_INCIDENT.get(incident.type.value)
        if name is None:
            raise DbSinkError(f"incident type {incident.type.value!r} has no database code")
        db_id = crud.log_incident(self.run_id, name, incident.severity, incident.node_id,
                                  incident.lat, incident.lon, incident.reported_at)
        self.incident_db_ids[engine_id] = db_id
        self.counts["incidents"] += 1

    def _unit(self, engine_unit_id: int) -> int:
        try:
            return self.unit_db_ids[engine_unit_id]
        except KeyError:
            raise DbSinkError(f"engine unit {engine_unit_id} has no database unit") from None

    # DispatchRecorder protocol (Ryan's)
    def dispatched(self, record: Any) -> None:
        db_incident = self.incident_db_ids[record.incident_id]
        dispatch_id = crud.log_dispatch(db_incident, self._unit(record.unit_id),
                                        record.assigned_at, record.planned_drive_s)
        self.dispatch_db_ids[record.incident_id] = dispatch_id
        self.counts["dispatches"] += 1

    def arrived(self, record: Any) -> None:
        crud.mark_arrived(self.dispatch_db_ids[record.incident_id], record.arrived_at)
        self.counts["arrivals"] += 1

    def completed(self, record: Any) -> None:
        crud.mark_completed(self.dispatch_db_ids[record.incident_id], record.completed_at)
        self.counts["completions"] += 1

    def returned_home(self, unit_id: int, node_id: int) -> None:
        crud.unit_returned(self._unit(unit_id))
        self.counts["returns"] += 1

    def finish(self) -> dict[str, int]:
        """Mark the run finished and detach from the engine. Returns the rows written."""
        crud.finish_run(self.run_id)
        if self._engine is not None:
            del self._report_owner.report       # drop the instance wrapper; the class method returns
            self._engine._recorder = None
            self._engine = None
        return dict(self.counts)
