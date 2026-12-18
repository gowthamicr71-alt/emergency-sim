"""REST + WebSocket API, run against the FakeEngine (no database, no network)."""
import asyncio
import sys
import types
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import PROJECT_ROOT, Settings
from app.main import ConnectionManager, create_app
from app.sim.snapshot import validate_snapshot

IN_AREA = {"lat": 12.9300, "lon": 77.5850}
BASE = Settings(data_dir=PROJECT_ROOT / "data", tick_real_s=0.02, sim_speed=10.0)


@pytest.fixture
def client():
    with TestClient(create_app(BASE, start_loop=False)) as c:
        yield c


def engine_of(c):
    return c.app.state.sim.engine


def clock_of(c):
    """Pause, resume and speed live in the server (Ryan's engine has none)."""
    return c.app.state.sim


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["engine"] == "fake"


@pytest.mark.parametrize("path,kind", [("/units", list), ("/incidents", list), ("/kpis", dict),
                                       ("/results", list), ("/hotspots", dict)])
def test_get_endpoints(client, path, kind):
    r = client.get(path)
    assert r.status_code == 200
    assert isinstance(r.json(), kind)


def test_units_match_snapshot(client):
    units = client.get("/units").json()
    assert len(units) == len(engine_of(client).vehicles)
    assert {"id", "type", "status", "lat", "lon", "incident_id"} <= set(units[0])


def test_hotspots_is_feature_collection(client):
    assert client.get("/hotspots").json()["type"] == "FeatureCollection"


def test_control_pause_start_speed(client):
    clock = clock_of(client)
    assert client.post("/control", json={"action": "pause"}).json() == {"ok": True}
    assert clock.paused and client.get("/health").status_code == 200
    client.post("/control", json={"action": "start"})
    assert not clock.paused
    client.post("/control", json={"action": "speed", "speed": 60})
    assert clock.speed == 60


@pytest.mark.parametrize("body", [
    {"action": "fly"}, {"action": "speed"}, {"action": "speed", "speed": -1},
    {"action": "speed", "speed": 10_000}, {"action": "strategy"},
    {"action": "strategy", "strategy": "random"}, {}])
def test_control_validation(client, body):
    assert client.post("/control", json=body).status_code == 422


def test_strategy_switch_rebuilds_engine(client):
    old = engine_of(client)
    client.post("/control", json={"action": "speed", "speed": 30})
    r = client.post("/control", json={"action": "strategy", "strategy": "naive"})
    assert r.status_code == 200
    new = engine_of(client)
    assert new is not old and clock_of(client).strategy == "naive"
    assert clock_of(client).speed == 30 and client.get("/kpis").status_code == 200


def test_add_incident(client):
    r = client.post("/incidents", json={**IN_AREA, "type": "fire", "severity": 4})
    assert r.status_code == 201 and r.json()["ok"] is True
    incs = client.get("/incidents").json()
    assert any(i["id"] == r.json()["id"] and i["type"] == "fire" and i["severity"] == 4
               for i in incs)


@pytest.mark.parametrize("body", [
    {"lat": 12.93},                                    # lon missing
    {"lat": 120, "lon": 77.58},                        # impossible latitude
    {**IN_AREA, "severity": 9},
    {**IN_AREA, "type": "alien"},                      # engine rejects unknown type
    {"lat": 13.5, "lon": 77.58},                       # far outside the area
])
def test_add_incident_validation(client, body):
    assert client.post("/incidents", json=body).status_code == 422


def test_add_jam(client):
    r = client.post("/jams", json={**IN_AREA, "factor": 5, "minutes": 10})
    assert r.status_code == 201
    e = engine_of(client)
    e.tick(5)
    assert any(f >= 5 for _, _, f in e.traffic.congested_edges(2.0))


@pytest.mark.parametrize("body", [
    {**IN_AREA, "factor": 0.5}, {**IN_AREA, "factor": 99}, {**IN_AREA, "minutes": 0},
    {"lat": 13.5, "lon": 77.58}])
def test_add_jam_validation(client, body):
    assert client.post("/jams", json=body).status_code == 422


def test_cors_allows_dev_origin(client):
    r = client.get("/kpis", headers={"Origin": "http://localhost:5173"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    r = client.get("/kpis", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in r.headers


def test_websocket_sends_snapshot(client):
    with client.websocket_connect("/ws") as ws:
        validate_snapshot(ws.receive_json())


def test_two_websocket_clients_and_cleanup(client):
    with client.websocket_connect("/ws") as a, client.websocket_connect("/ws") as b:
        a.receive_json()
        b.receive_json()
        assert len(client.app.state.sim.manager.clients) == 2
    client.get("/health")                      # let the server notice the closes
    assert len(client.app.state.sim.manager.clients) == 0


def test_live_loop_streams_ticks():
    with TestClient(create_app(BASE, start_loop=True)) as c:
        with c.websocket_connect("/ws") as ws:
            times = [ws.receive_json()["sim_time"] for _ in range(4)]
    assert times[-1] > times[0]


def test_results_from_a_configured_source(monkeypatch):
    mod = types.ModuleType("fake_results_mod")
    mod.rows = lambda: [{"strategy": "smart", "avg_response_min": 5.1}]
    monkeypatch.setitem(sys.modules, "fake_results_mod", mod)
    with TestClient(create_app(replace(BASE, results_source="fake_results_mod:rows"),
                               start_loop=False)) as c:
        assert c.get("/results").json() == [{"strategy": "smart", "avg_response_min": 5.1}]


def test_results_runtime_failure_returns_500_not_empty(monkeypatch):
    # A configured source that fails while querying is a server error, not "no runs".
    mod = types.ModuleType("broken_results_mod")

    def boom():
        raise ConnectionError("database is down")
    mod.rows = boom
    monkeypatch.setitem(sys.modules, "broken_results_mod", mod)
    with TestClient(create_app(replace(BASE, results_source="broken_results_mod:rows"),
                               start_loop=False)) as c:
        resp = c.get("/results")
        assert resp.status_code == 500
        assert "database is down" in resp.json()["detail"]


def test_results_missing_configuration_returns_503(monkeypatch):
    # RESULTS_SOURCE=gowthami without DATABASE_URL (or the Gowthami paths) is a configuration
    # problem: 503, and nothing is queried.
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("GOWTHAMI_BACKEND", raising=False)
    monkeypatch.delenv("GOWTHAMI_PYTHON", raising=False)
    with TestClient(create_app(replace(BASE, results_source="gowthami"), start_loop=False)) as c:
        resp = c.get("/results")
        assert resp.status_code == 503
        assert "not configured" in resp.json()["detail"]


def test_custom_engine_factory_is_checked():
    class Incomplete:            # has now_s but none of the methods
        now_s = 0.0

    with pytest.raises(TypeError, match="engine contract"):
        with TestClient(create_app(BASE, engine_factory=lambda **kw: Incomplete(),
                                   start_loop=False)):
            pass


def test_broadcast_drops_dead_and_slow_clients():
    class Good:
        def __init__(self):
            self.sent = []

        async def send_text(self, text):
            self.sent.append(text)

        async def close(self, code=1000):
            pass

    class Dead(Good):
        async def send_text(self, text):
            raise RuntimeError("socket closed")

    class Slow(Good):
        async def send_text(self, text):
            await asyncio.sleep(1)

    async def scenario():
        m = ConnectionManager(send_timeout_s=0.05)
        good, dead, slow = Good(), Dead(), Slow()
        m.clients |= {good, dead, slow}
        await m.broadcast({"x": 1})
        return m, good

    m, good = asyncio.run(scenario())
    assert m.clients == {good} and good.sent == ['{"x":1}']
