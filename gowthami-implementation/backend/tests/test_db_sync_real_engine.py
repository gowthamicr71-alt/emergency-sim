"""Ryan's real engine writing to PostgreSQL through app.integration.db_sync.

Needs RYAN_REPO (Ryan's sim/ and core/) and TEST_DATABASE_URL (a database whose name ends in _test;
the fresh_db fixture drops and recreates its public schema). Skipped otherwise.
"""
import os
from pathlib import Path

import pytest

from app.integration import ryan_runner as R

RYAN_REPO = os.environ.get("RYAN_REPO", "").strip()
needs_ryan = pytest.mark.skipif(
    not RYAN_REPO or not os.path.exists(os.path.join(RYAN_REPO, "sim", "engine.py")),
    reason="set RYAN_REPO to the folder that contains Ryan's sim/ and core/",
)
CACHE = Path(os.environ.get("MAP_CACHE", str(R.DEFAULT_MAP_CACHE)))
# Tests never download the map: without the cached graph they skip (Ryan's loader would fetch it
# from OpenStreetMap otherwise). Build the cache once with scripts/run_real_engine.py.
needs_map = pytest.mark.skipif(
    not (CACHE / "cache" / "graph.graphml").exists(),
    reason="no cached road graph under MAP_CACHE (tests do not download the map)",
)


@needs_ryan
@needs_map
def test_real_engine_events_land_in_postgres(fresh_db):
    from sqlalchemy import func, select

    from app.db import crud, seed
    from app.db.models import Dispatch, Incident, SimRun, Unit
    from app.db.session import session_scope
    from app.integration.db_sync import DbSink

    ryan = R.import_ryan(RYAN_REPO)
    graph = R.load_graph(ryan, CACHE)
    seed.seed_all(graph)
    with session_scope() as s:
        assert s.execute(select(func.count()).select_from(Unit)).scalar_one() == 18

    # Incidents stop at the 2 h horizon, so the drain only finishes work already dispatched.
    engine, _recorder, _log = R.build_engine(ryan, graph, seed=5, strategy="smart", rate_per_hour=6,
                                             horizon_s=2 * 3600)
    sink = DbSink.start(engine, strategy="smart", seed=5, sim_hours=2, rate_per_hour=6)
    info = R.run_horizon(engine, 2 * 3600)
    for _ in range(20000):                       # let every answered unit finish its scene work
        snap = engine.snapshot()
        if snap.completed >= snap.dispatched:
            break
        engine.tick(5.0)
    counts = sink.finish()

    snap = engine.snapshot()
    assert counts["incidents"] == info["reported"] == snap.reported
    assert counts["dispatches"] == info["dispatched"]
    assert counts["arrivals"] == info["arrived"]
    assert counts["completions"] == snap.completed

    with session_scope() as s:
        run = s.get(SimRun, sink.run_id)
        assert run.finished_at is not None and run.strategy == "SMART"
        n_incidents = s.execute(select(func.count()).select_from(Incident)
                               .where(Incident.run_id == sink.run_id)).scalar_one()
        n_dispatch = s.execute(select(func.count()).select_from(Dispatch)
                               .join(Incident, Dispatch.incident_id == Incident.id)
                               .where(Incident.run_id == sink.run_id)).scalar_one()
        n_arrived = s.execute(select(func.count()).select_from(Dispatch)
                              .join(Incident, Dispatch.incident_id == Incident.id)
                              .where(Incident.run_id == sink.run_id, Dispatch.arrived_at.is_not(None))
                              ).scalar_one()
    assert n_incidents == counts["incidents"]
    assert n_dispatch == counts["dispatches"]
    assert n_arrived == counts["arrivals"]

    kpis = crud.run_kpis(crud.run_inputs()[sink.run_id])
    assert kpis["avg_response_min"] > 0 and kpis["incidents_answered"] == counts["arrivals"]
