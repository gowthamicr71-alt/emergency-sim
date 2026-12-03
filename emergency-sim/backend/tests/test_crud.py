# backend/tests/test_crud.py
"""Exercises every CRUD function the engine calls, the way the engine calls them.

Lets you test crud.py before Ryan's engine exists. Needs the seeded database
(python -m app.db.seed). The test run is deleted at the end (ON DELETE CASCADE removes
its incidents, dispatches and traffic rows), and the unit is set back to idle.
"""
import numpy as np
import pytest
from sqlalchemy import text

from app.db import crud
from app.db.session import db_engine
from app.sim.entities import Incident


def scalar(sql, **params):
    with db_engine.connect() as c:
        return c.execute(text(sql), params).scalar()


@pytest.fixture
def run_id():
    if not scalar("SELECT COUNT(*) FROM unit"):
        pytest.skip("database is empty: run  python -m app.db.seed  first")
    rid = crud.create_run("smart", {"seed": 99, "test": True})
    yield rid
    with db_engine.begin() as c:
        c.execute(text("DELETE FROM sim_run WHERE run_id = :r"), {"r": rid})
        c.execute(text("UPDATE unit SET status = 'idle' WHERE unit_id = 1"))


def test_one_full_trip(run_id):
    # numpy values on purpose: the engine produces these, and they must not break inserts
    inc = Incident(1, "cardiac", "ambulance", np.int64(5), np.int64(42),
                   np.float64(12.93), np.float64(77.58), np.float64(30000.0))
    iid = crud.log_incident(run_id, inc)
    assert scalar("SELECT status FROM incident WHERE incident_id = :i", i=iid) == "waiting"

    did = crud.log_dispatch(run_id, iid, 1, np.float64(30010.0), np.float64(240.0),
                            np.float64(1.8))
    assert scalar("SELECT status FROM incident WHERE incident_id = :i", i=iid) == "assigned"
    assert scalar("SELECT status FROM unit WHERE unit_id = 1") == "en_route"    # trigger

    crud.mark_arrived(did, np.float64(30260.0), np.float64(250.0))
    assert scalar("SELECT status FROM incident WHERE incident_id = :i", i=iid) == "on_scene"

    crud.mark_completed(did, 31460.0)
    crud.close_incident(iid)
    assert scalar("SELECT status FROM incident WHERE incident_id = :i", i=iid) == "closed"

    crud.log_traffic(run_id, [(1, 2, np.float64(30000.0), np.float64(2.347))])
    stored = scalar("SELECT congestion_factor FROM traffic_snapshot WHERE run_id = :r", r=run_id)
    assert float(stored) == 2.35            # NUMERIC(4,2) comes back as a Decimal

    crud.finish_run(run_id)
    rows = {r["strategy"]: r for r in crud.kpis_by_strategy()}
    assert "smart" in rows and rows["smart"]["trips"] >= 1
    assert isinstance(rows["smart"]["avg_response_min"], float)


def test_reset_units(run_id):
    with db_engine.begin() as c:
        c.execute(text("UPDATE unit SET status = 'en_route' WHERE unit_id = 1"))
    crud.reset_units()
    assert scalar("SELECT COUNT(*) FROM unit WHERE status <> 'idle'") == 0
