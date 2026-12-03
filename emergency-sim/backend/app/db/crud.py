# backend/app/db/crud.py
"""Every database write and read the simulator needs (the contract Ryan's engine calls).

Each function opens a short transaction. `SessionLocal.begin()` commits at the end of
the `with` block, or rolls back if anything inside it raises an error.

NumPy numbers (np.float64) are not plain Python floats and psycopg2 sends them as the
text 'np.float64(1.65)', which PostgreSQL rejects. That is why every value is wrapped
in float() or int() before it is written.
"""
from decimal import Decimal
from functools import cache

from sqlalchemy import insert, select, text, update

from app.db import models as m
from app.db.session import SessionLocal, db_engine


# ---------------------------------------------------------------- runs and units
def create_run(strategy, params):
    """Start a simulation run; returns its run_id."""
    with SessionLocal.begin() as s:
        run = m.SimRun(strategy=strategy, params=params)
        s.add(run)
        s.flush()                       # the database fills in run_id here
        return run.run_id


def finish_run(run_id):
    """Mark a headless run as complete so it counts in the KPI results."""
    with db_engine.begin() as c:
        c.execute(text("UPDATE sim_run SET params = params || '{\"finished\": true}' "
                       "WHERE run_id = :r"), {"r": run_id})


def reset_units():
    """Every unit back to idle at the start of a run."""
    with db_engine.begin() as c:
        c.execute(text("UPDATE unit SET status = 'idle'"))


@cache
def itype_id(name):
    """incident_type.itype_id for a type name such as 'cardiac' (looked up once, then cached)."""
    with SessionLocal() as s:
        return s.scalar(select(m.IncidentType.itype_id).where(m.IncidentType.name == name))


# ---------------------------------------------------------------- incident life cycle
def log_incident(run_id, inc):
    """Store a new incident; returns its incident_id in the database (inc.db_id)."""
    with SessionLocal.begin() as s:
        row = m.Incident(itype_id=itype_id(inc.type_name), run_id=run_id,
                         severity=int(inc.severity), lat=float(inc.lat), lon=float(inc.lon),
                         node_id=int(inc.node_id), reported_at=float(inc.reported_at))
        s.add(row)
        s.flush()
        return row.incident_id


def log_dispatch(run_id, incident_db_id, unit_id, assigned_at, predicted_eta_s, route_km):
    """A unit was sent. The trigger trg_busy marks the unit en_route. Returns dispatch_id."""
    with SessionLocal.begin() as s:
        row = m.Dispatch(incident_id=incident_db_id, unit_id=int(unit_id), run_id=run_id,
                         assigned_at=float(assigned_at), predicted_eta_s=float(predicted_eta_s),
                         route_km=float(route_km))
        s.add(row)
        s.execute(update(m.Incident).where(m.Incident.incident_id == incident_db_id)
                  .values(status="assigned"))
        s.flush()
        return row.dispatch_id


def mark_arrived(dispatch_id, arrived_at, actual_eta_s):
    """The unit reached the scene."""
    with SessionLocal.begin() as s:
        d = s.get(m.Dispatch, dispatch_id)
        d.arrived_at, d.actual_eta_s = float(arrived_at), float(actual_eta_s)
        s.get(m.Incident, d.incident_id).status = "on_scene"


def mark_completed(dispatch_id, completed_at):
    """The unit left the scene."""
    with SessionLocal.begin() as s:
        s.get(m.Dispatch, dispatch_id).completed_at = float(completed_at)


def close_incident(incident_db_id):
    with SessionLocal.begin() as s:
        s.get(m.Incident, incident_db_id).status = "closed"


def log_traffic(run_id, rows):
    """rows = [(edge_u, edge_v, sim_time, congestion_factor), ...] in one batch insert."""
    if not rows:
        return
    with SessionLocal.begin() as s:
        s.execute(insert(m.TrafficSnapshot),
                  [{"run_id": run_id, "edge_u": int(u), "edge_v": int(v), "sim_time": float(t),
                    "congestion_factor": round(float(f), 2)} for u, v, t, f in rows])


# ---------------------------------------------------------------- KPIs (week 9)
# Response time = report -> arrival on scene, so it includes the wait for a free unit.
# Only runs that run_headless.py finished are counted, so live demo runs never pollute it.
KPI_SQL = text("""
SELECT r.strategy,
       COUNT(*) AS trips,
       ROUND((AVG(d.arrived_at - i.reported_at) / 60)::numeric, 2)        AS avg_response_min,
       ROUND((PERCENTILE_CONT(0.9) WITHIN GROUP
              (ORDER BY d.arrived_at - i.reported_at) / 60)::numeric, 2)   AS p90_response_min,
       ROUND(100.0 * AVG(CASE WHEN d.arrived_at - i.reported_at <= 480
                              THEN 1 ELSE 0 END), 1)                       AS pct_within_8_min,
       ROUND(AVG(d.assigned_at - i.reported_at)::numeric, 1)               AS avg_queue_wait_s,
       ROUND(AVG(ABS(d.predicted_eta_s - d.actual_eta_s))::numeric, 1)     AS eta_mae_s
FROM dispatch d
JOIN incident i ON i.incident_id = d.incident_id
JOIN sim_run r  ON r.run_id = d.run_id
WHERE d.arrived_at IS NOT NULL
  AND r.params ->> 'finished' = 'true'
GROUP BY r.strategy
ORDER BY r.strategy
""")


def kpis_by_strategy():
    """One dict per strategy: trips, avg/p90 response (min), % within 8 min, queue wait, ETA MAE."""
    with db_engine.connect() as c:
        rows = c.execute(KPI_SQL)
        # ROUND() returns Decimal; turn it into float so the result is plain JSON for the API
        return [{k: float(v) if isinstance(v, Decimal) else v for k, v in r._mapping.items()}
                for r in rows]
