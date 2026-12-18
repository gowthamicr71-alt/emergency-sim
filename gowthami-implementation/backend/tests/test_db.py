# Database tests on Ryan's schema. They need TEST_DATABASE_URL (a database whose name ends in _test).
import pytest
from sqlalchemy import select, text

from app.db import crud, seed
from app.db.models import Base, Dispatch, Incident, SimRun, Unit
from app.db.session import session_scope


@pytest.fixture
def seeded(fresh_db, graph):
    """A brand-new schema for every test (the session-level fresh_db only creates it once)."""
    import psycopg2
    from pathlib import Path

    from app.db import session as S

    S.dispose()
    conn = psycopg2.connect(fresh_db)
    conn.autocommit = True
    conn.cursor().execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    conn.cursor().execute((Path(__file__).resolve().parents[1] / "app" / "db" / "schema.sql")
                          .read_text(encoding="utf-8"))
    conn.close()
    S.configure(fresh_db)
    seed.seed_all(graph)
    return fresh_db


def test_reference_rows_come_from_the_schema(seeded):
    counts = seed.counts()
    assert counts["unit_type"] == 3 and counts["incident_type"] == 4


def test_seed_counts_and_second_run_adds_nothing(seeded, graph):
    assert seed.counts()["station"] == 9 and seed.counts()["unit"] == 18
    assert all(v == 0 for v in seed.seed_all(graph).values())


def test_orm_matches_the_database(seeded):
    """Every ORM table and column exists in the database (catches schema drift)."""
    with session_scope() as s:
        cols = {(r[0], r[1]) for r in s.execute(text(
            "SELECT table_name, column_name FROM information_schema.columns "
            "WHERE table_schema = 'public'"))}
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            assert (table.name, column.name) in cols, f"{table.name}.{column.name} missing in DB"


def test_dispatch_marks_unit_and_incident_in_one_transaction(seeded):
    run = crud.create_run("smart", seed=1, sim_hours=2)
    inc = crud.log_incident(run, "cardiac", 5, node_id=1, lat=12.92, lon=77.58, reported_at=100.0)
    unit = _some_unit_id()
    crud.log_dispatch(inc, unit, assigned_at=110.0, route_time_s=300.0)
    with session_scope() as s:
        assert s.get(Unit, unit).status == "EN_ROUTE"
        assert s.get(Incident, inc).status == "DISPATCHED"


def test_one_unit_cannot_take_two_open_dispatches(seeded):
    run = crud.create_run("naive", seed=2, sim_hours=2)
    unit = _some_unit_id()
    a = crud.log_incident(run, "fire", 3, node_id=1, lat=12.92, lon=77.58, reported_at=10.0)
    b = crud.log_incident(run, "fire", 4, node_id=1, lat=12.92, lon=77.58, reported_at=11.0)
    crud.log_dispatch(a, unit, assigned_at=12.0, route_time_s=60.0)
    with pytest.raises(crud.DispatchRejected):
        crud.log_dispatch(b, unit, assigned_at=13.0, route_time_s=60.0)
    with session_scope() as s:
        assert s.execute(select(Dispatch).where(Dispatch.incident_id == b)).first() is None


def test_raw_sql_double_booking_is_refused_by_the_database(seeded):
    """Bypass the application: the partial unique index still refuses it."""
    from sqlalchemy.exc import IntegrityError
    run = crud.create_run("smart", seed=3, sim_hours=2)
    unit = _some_unit_id()
    a = crud.log_incident(run, "crime", 2, node_id=1, lat=12.92, lon=77.58, reported_at=1.0)
    b = crud.log_incident(run, "crime", 2, node_id=1, lat=12.92, lon=77.58, reported_at=2.0)
    crud.log_dispatch(a, unit, assigned_at=3.0, route_time_s=10.0)
    with pytest.raises(IntegrityError):
        with session_scope() as s:
            s.execute(text("INSERT INTO dispatch (incident_id, unit_id, assigned_at, route_time_s) "
                           "VALUES (:i, :u, 4.0, 10.0)"), {"i": b, "u": unit})


def test_lifecycle_and_kpis(seeded):
    run = crud.create_run("smart", seed=4, sim_hours=1)
    inc = crud.log_incident(run, "accident", 3, node_id=1, lat=12.92, lon=77.58, reported_at=100.0)
    unit = _some_unit_id()
    d = crud.log_dispatch(inc, unit, assigned_at=130.0, route_time_s=90.0)
    crud.mark_arrived(d, arrived_at=220.0)
    crud.mark_completed(d, completed_at=900.0)
    crud.unit_returned(unit)
    crud.finish_run(run)
    rows = [r for r in crud.kpis_per_run() if r["seed"] == 4]
    assert rows and rows[0]["incidents_answered"] == 1
    assert rows[0]["avg_response_min"] == pytest.approx(2.0)       # (220 - 100) / 60
    with session_scope() as s:
        assert s.get(SimRun, run).finished_at is not None


def _some_unit_id() -> int:
    with session_scope() as s:
        return int(s.execute(select(Unit.id).order_by(Unit.id)).scalars().first())
