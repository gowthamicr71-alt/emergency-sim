# backend/tests/test_db.py
import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from app.db.session import db_engine

@pytest.fixture
def conn():
    with db_engine.connect() as check:
        if not check.execute(text("SELECT COUNT(*) FROM unit")).scalar():
            pytest.skip("database is empty: run  python -m app.db.seed  first")
    with db_engine.connect() as c:
        tx = c.begin()
        yield c
        tx.rollback()

def new_incident(conn, status="waiting", severity=4):
    run = conn.execute(text("INSERT INTO sim_run(strategy) VALUES ('smart') "
                            "RETURNING run_id")).scalar()
    iid = conn.execute(text(
        "INSERT INTO incident(itype_id, run_id, severity, lat, lon, node_id, reported_at, status) "
        "VALUES (1, :r, :s, 12.93, 77.58, 1, 0, :st) RETURNING incident_id"),
        {"r": run, "s": severity, "st": status}).scalar()
    return run, iid

def test_trigger_marks_unit_busy(conn):
    run, iid = new_incident(conn)
    conn.execute(text("UPDATE unit SET status = 'idle' WHERE unit_id = 1"))
    conn.execute(text("INSERT INTO dispatch(incident_id, unit_id, run_id, assigned_at) "
                      "VALUES (:i, 1, :r, 5)"), {"i": iid, "r": run})
    assert conn.execute(text("SELECT status FROM unit WHERE unit_id = 1")).scalar() == "en_route"

def test_view_hides_closed_incidents(conn):
    _, closed = new_incident(conn, status="closed")
    _, open_ = new_incident(conn, status="waiting")
    ids = set(conn.execute(text("SELECT incident_id FROM v_open_incidents")).scalars())
    assert open_ in ids and closed not in ids

def test_check_rejects_bad_severity(conn):
    with pytest.raises(IntegrityError):
        new_incident(conn, severity=7)

def test_arrival_cannot_be_before_dispatch(conn):
    run, iid = new_incident(conn)
    with pytest.raises(IntegrityError):
        conn.execute(text("INSERT INTO dispatch(incident_id, unit_id, run_id, assigned_at, "
                          "arrived_at) VALUES (:i, 1, :r, 100, 50)"), {"i": iid, "r": run})
