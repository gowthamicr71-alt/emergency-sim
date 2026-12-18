# backend/app/db/crud.py   (owner: Gowthami)
"""Database operations for the simulation and the KPIs, on Ryan's schema (app/db/models.py).

Each function is one short transaction. A function either commits everything it changed or
changes nothing. Two dispatches for the same unit cannot both succeed: the database refuses a
second open dispatch for a unit (partial unique index uq_dispatch_one_open_per_unit), and an
incident can have only one dispatch (unique incident_id). Both show up here as DispatchRejected.

Names used by the simulator (generator types, lower-case strategies and policies) are mapped to
Ryan's codes (MEDICAL, NAIVE, FCFS, ...) in one place, below.

Times are simulation seconds since the start of the run (Ryan's convention, sim_run/incident/dispatch).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError

from app.analytics import kpis as K
from app.db.models import Dispatch, Incident, IncidentType, SimRun, Unit, UnitType
from app.db.session import session_scope

# generator / simulator name -> Ryan's code
INCIDENT_CODE = {"cardiac": "MEDICAL", "accident": "TRAFFIC_ACCIDENT", "fire": "FIRE", "crime": "CRIME"}
UNIT_TYPE_CODE = {"ambulance": "AMBULANCE", "fire_engine": "FIRE_ENGINE", "patrol_car": "POLICE_CAR"}
STRATEGY_CODE = {"naive": "NAIVE", "smart": "SMART"}
POLICY_CODE = {"fcfs": "FCFS", "priority": "PRIORITY", "priority_ageing": "PRIORITY_AGEING"}
STRATEGY_NAME = {v: k for k, v in STRATEGY_CODE.items()}
SECONDS_PER_HOUR = 3600.0


class CrudError(RuntimeError):
    """An operation was asked to do something the data does not allow."""


class DispatchRejected(CrudError):
    """The unit already has an open dispatch, or the incident is already dispatched: nothing was written."""


def _code(table: dict[str, str], name: str, what: str) -> str:
    try:
        return table[name]
    except KeyError:
        raise ValueError(f"{what} must be one of {sorted(table)}, got {name!r}") from None


# ---------------------------------------------------------------- runs
def create_run(strategy: str, seed: int, sim_hours: float, policy: str = "fcfs",
               rate_per_hour: float | None = None) -> int:
    """Start a run (sim_run row) and return its run_id."""
    if sim_hours <= 0:
        raise ValueError("sim_hours must be above 0")
    if rate_per_hour is not None and rate_per_hour <= 0:
        raise ValueError("rate_per_hour must be above 0")
    row = SimRun(strategy=_code(STRATEGY_CODE, strategy, "strategy"), seed=int(seed),
                 policy=_code(POLICY_CODE, policy, "policy"), sim_hours=float(sim_hours),
                 rate_per_hour=None if rate_per_hour is None else float(rate_per_hour))
    with session_scope() as s:
        s.add(row)
        s.flush()
        return int(row.id)


def finish_run(run_id: int) -> None:
    """Mark a run finished. Only finished runs enter the KPIs."""
    with session_scope() as s:
        run = s.get(SimRun, int(run_id), with_for_update=True)
        if run is None:
            raise CrudError(f"run {run_id} does not exist")
        if run.finished_at is not None:
            raise CrudError(f"run {run_id} is already finished")
        run.finished_at = datetime.now(timezone.utc)


def reset_units() -> int:
    """Set every unit to IDLE before a new run. Returns how many were reset. History is kept."""
    with session_scope() as s:
        result = s.execute(update(Unit).values(status="IDLE"))
        return int(result.rowcount or 0)


# ---------------------------------------------------------------- incidents and dispatches
def log_incident(run_id: int, type_name: str, severity: int, node_id: int, lat: float, lon: float,
                 reported_at: float) -> int:
    """Store a reported incident (status OPEN). Returns its id."""
    code = _code(INCIDENT_CODE, type_name, "incident type")
    with session_scope() as s:
        type_id = s.execute(select(IncidentType.id).where(IncidentType.code == code)).scalar_one_or_none()
        if type_id is None:
            raise LookupError(f"incident type {code} is not in the database; run the seed first")
        row = Incident(run_id=int(run_id), incident_type_id=int(type_id), severity=int(severity),
                       node_id=int(node_id), lat=float(lat), lon=float(lon),
                       reported_at=float(reported_at), status="OPEN")
        s.add(row)
        s.flush()
        return int(row.id)


def log_dispatch(incident_id: int, unit_id: int, assigned_at: float, route_time_s: float) -> int:
    """Send a unit to an incident. Returns the dispatch id.

    The trigger marks the unit EN_ROUTE and the incident DISPATCHED in the same transaction.
    Raises DispatchRejected (and writes nothing) if the unit or the incident is already taken.
    """
    with session_scope() as s:
        row = Dispatch(incident_id=int(incident_id), unit_id=int(unit_id),
                       assigned_at=float(assigned_at), route_time_s=float(route_time_s))
        try:
            s.add(row)
            s.flush()
        except IntegrityError as exc:
            raise DispatchRejected(f"database refused dispatch: {exc.orig}") from exc
        return int(row.id)


def mark_arrived(dispatch_id: int, arrived_at: float) -> None:
    """The unit reached the scene: the unit is ON_SCENE."""
    with session_scope() as s:
        d = s.get(Dispatch, int(dispatch_id), with_for_update=True)
        if d is None:
            raise CrudError(f"dispatch {dispatch_id} does not exist")
        if d.arrived_at is not None:
            raise CrudError(f"dispatch {dispatch_id} has already arrived")
        if float(arrived_at) < d.assigned_at:
            raise CrudError("a unit cannot arrive before it was assigned")
        d.arrived_at = float(arrived_at)
        unit = s.get(Unit, d.unit_id, with_for_update=True)
        unit.status = "ON_SCENE"


def mark_completed(dispatch_id: int, completed_at: float) -> None:
    """Scene work finished: the incident is RESOLVED and the unit RETURNING."""
    with session_scope() as s:
        d = s.get(Dispatch, int(dispatch_id), with_for_update=True)
        if d is None:
            raise CrudError(f"dispatch {dispatch_id} does not exist")
        if d.arrived_at is None:
            raise CrudError(f"dispatch {dispatch_id} has not arrived yet")
        if d.completed_at is not None:
            raise CrudError(f"dispatch {dispatch_id} is already completed")
        d.completed_at = float(completed_at)
        s.get(Incident, d.incident_id, with_for_update=True).status = "RESOLVED"
        s.get(Unit, d.unit_id, with_for_update=True).status = "RETURNING"


def unit_returned(unit_id: int) -> None:
    """The unit is back at its station and idle again."""
    with session_scope() as s:
        unit = s.get(Unit, int(unit_id), with_for_update=True)
        if unit is None:
            raise CrudError(f"unit {unit_id} does not exist")
        unit.status = "IDLE"


# ---------------------------------------------------------------- KPI inputs
def run_inputs() -> dict[int, dict]:
    """Raw KPI inputs per finished run. Nothing is aggregated here.

    {run_id: {"strategy", "seed", "policy", "incidents": [...], "dispatches": [...],
              "n_units", "horizon_s", "unanswered"}}
    Strategy is returned in lower case ("naive" / "smart").
    """
    with session_scope() as s:
        runs = s.execute(select(SimRun.id, SimRun.strategy, SimRun.seed, SimRun.policy, SimRun.sim_hours,
                                SimRun.rate_per_hour)
                         .where(SimRun.finished_at.is_not(None))
                         .order_by(SimRun.id)).all()
        if not runs:
            return {}
        ids = [int(r.id) for r in runs]
        n_units = int(s.execute(select(func.count()).select_from(Unit)).scalar() or 0)
        # Every incident, with its dispatch (if any): arrival comes from the dispatch row.
        inc_rows = s.execute(
            select(Incident.id, Incident.run_id, Incident.reported_at, Dispatch.assigned_at,
                   Dispatch.arrived_at)
            .select_from(Incident).outerjoin(Dispatch, Dispatch.incident_id == Incident.id)
            .where(Incident.run_id.in_(ids))).all()
        disp_rows = s.execute(
            select(Dispatch.id, Incident.run_id, Dispatch.assigned_at, Dispatch.arrived_at,
                   Dispatch.completed_at, Dispatch.route_time_s, Dispatch.unit_id)
            .join(Incident, Incident.id == Dispatch.incident_id)
            .where(Incident.run_id.in_(ids))).all()
    out: dict[int, dict] = {}
    for r in runs:
        out[int(r.id)] = {"strategy": STRATEGY_NAME[r.strategy], "seed": int(r.seed),
                          "policy": r.policy,
                          "rate_per_hour": None if r.rate_per_hour is None else float(r.rate_per_hour),
                          "incidents": [], "dispatches": [],
                          "n_units": n_units, "horizon_s": float(r.sim_hours) * SECONDS_PER_HOUR,
                          "unanswered": 0}
    for _incident_id, run_id, reported, assigned, arrived in inc_rows:
        out[int(run_id)]["incidents"].append({"reported_at": float(reported),
                                              "assigned_at": None if assigned is None else float(assigned),
                                              "arrived_at": None if arrived is None else float(arrived)})
        if arrived is None:
            out[int(run_id)]["unanswered"] += 1
    for _did, run_id, assigned, arrived, completed, route, unit in disp_rows:
        out[int(run_id)]["dispatches"].append({
            "assigned_at": float(assigned),
            "arrived_at": None if arrived is None else float(arrived),
            "completed_at": None if completed is None else float(completed),
            "predicted_eta_s": float(route),
            "actual_eta_s": None if arrived is None else float(arrived) - float(assigned),
            "unit_id": int(unit)})
    # Utilisation is measured over [0, calc_interval_s]: the horizon, or later if dispatches were still
    # finishing after it. Simulation time starts at 0, so completion times are already relative to start.
    for run in out.values():
        last_done = max((d["completed_at"] for d in run["dispatches"] if d["completed_at"] is not None),
                        default=0.0)
        run["calc_interval_s"] = max(run["horizon_s"], last_done)
    return out


def run_kpis(run: dict) -> dict:
    """KPIs for one run from run_inputs(). Missing values stay NaN."""
    responses = [K.response_minutes(i["reported_at"], i["arrived_at"]) for i in run["incidents"]]
    waits = [K.queue_wait_minutes(i["reported_at"], i["assigned_at"]) for i in run["incidents"]]
    busy = sum((d["completed_at"] - d["assigned_at"]) for d in run["dispatches"]
               if d["completed_at"] is not None)
    interval = run.get("calc_interval_s") or run.get("horizon_s")
    util = (K.utilisation(busy, run["n_units"], interval)
            if interval and run["n_units"] else float("nan"))
    return {
        "strategy": run["strategy"], "seed": run["seed"], "policy": run["policy"],
        "rate_per_hour": run.get("rate_per_hour"),
        "avg_response_min": K.average(responses),
        "p90_response_min": K.percentile(responses, 90),
        "within_8min": K.share_within(responses, K.RESPONSE_TARGET_MIN),
        "avg_queue_wait_min": K.average(waits),
        "eta_mae_s": K.eta_mae((d["actual_eta_s"], d["predicted_eta_s"]) for d in run["dispatches"]),
        "utilisation": util,
        "utilisation_interval_s": float(interval) if interval else float("nan"),
        "incidents_total": len(run["incidents"]),
        "incidents_answered": sum(1 for r in responses if r is not None),
        "incidents_unanswered": run["unanswered"],
    }


def kpis_by_strategy() -> list[dict]:
    """One aggregate row per (strategy, incident rate) over all finished runs.

    Each metric is the mean of the per-run values, so every run counts equally. Runs with no stored
    rate (stored before rate_per_hour existed) are left out: their rate is unknown, so they cannot be
    placed in a scenario.
    """
    per_run = [run_kpis(r) for r in run_inputs().values() if r.get("rate_per_hour") is not None]
    rows: list[dict] = []
    keys = sorted({(r["strategy"], r["rate_per_hour"]) for r in per_run},
                  key=lambda k: (k[1], k[0]))
    for strategy, rate in keys:
        mine = [r for r in per_run if r["strategy"] == strategy and r["rate_per_hour"] == rate]
        row = {"strategy": strategy, "rate_per_hour": rate, "runs": len(mine),
               # Counts are summed, never averaged away: unanswered incidents stay visible.
               "incidents_total": sum(r["incidents_total"] for r in mine),
               "incidents_answered": sum(r["incidents_answered"] for r in mine),
               "incidents_unanswered": sum(r["incidents_unanswered"] for r in mine)}
        for key in ("avg_response_min", "p90_response_min", "within_8min", "avg_queue_wait_min",
                    "eta_mae_s", "utilisation"):
            row[key] = K.average(r[key] for r in mine)
        rows.append(row)
    return rows


def kpis_per_run() -> list[dict]:
    """One row per finished run: the individual results, never averaged away."""
    rows = [run_kpis(r) for r in run_inputs().values()]
    return sorted(rows, key=lambda r: (r["strategy"], r["seed"]))


def counts() -> dict[str, int]:
    """Row counts of the main tables (used by the seed check and the tests)."""
    with session_scope() as s:
        return {name: int(s.execute(select(func.count()).select_from(model)).scalar() or 0)
                for name, model in (("unit_type", UnitType), ("incident_type", IncidentType),
                                    ("unit", Unit), ("sim_run", SimRun), ("incident", Incident),
                                    ("dispatch", Dispatch))}


__all__ = ["CrudError", "DispatchRejected", "create_run", "finish_run", "reset_units", "log_incident",
           "log_dispatch", "mark_arrived", "mark_completed", "unit_returned", "run_inputs",
           "run_kpis", "kpis_by_strategy", "kpis_per_run", "counts"]
