# backend/app/main.py   (owner: Macario)
"""FastAPI server: a thin layer between the engine and the browser.

It forwards commands to the engine and pushes one snapshot per tick to every open
WebSocket. No simulation logic lives here.

Time is driven by the server, the way Ryan's SimulationClock drives his engine: every
TICK_REAL_S real seconds the loop calls engine.tick(speed * TICK_REAL_S), unless paused,
then broadcasts engine.snapshot(). Pause, resume and speed are kept here, because Ryan's
engine does not have them.

Concurrency: the loop and every handler run on the event loop, so an engine call from a
handler never interleaves with tick(). No locks are needed.

Run:  cd backend && uvicorn app.main:app --reload
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import threading
from contextlib import asynccontextmanager
from typing import Any, Callable, Literal

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator

from app.adapters.contracts import STRATEGIES
from app.adapters.engine_adapter import build_engine, results_from_settings
from app.config import Settings, get_settings

log = logging.getLogger("app")


# ---------------------------------------------------------------- request bodies
class ControlIn(BaseModel):
    """start | pause | speed (needs speed) | strategy (needs strategy)."""
    action: Literal["start", "pause", "speed", "strategy"]
    speed: float | None = Field(default=None, gt=0, le=600)
    strategy: Literal["naive", "smart"] | None = None

    @model_validator(mode="after")
    def _needs_value(self) -> "ControlIn":
        if self.action == "speed" and self.speed is None:
            raise ValueError("action 'speed' needs a 'speed' value")
        if self.action == "strategy" and self.strategy is None:
            raise ValueError(f"action 'strategy' needs 'strategy' ({' or '.join(STRATEGIES)})")
        return self


class IncidentIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    type: str = Field(default="cardiac", min_length=1, max_length=40)
    severity: int | None = Field(default=None, ge=1, le=5)


class JamIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    factor: float = Field(default=4.0, ge=1.0, le=10.0)
    minutes: float = Field(default=15, gt=0, le=240)


# ---------------------------------------------------------------- websockets
class ConnectionManager:
    """Every open browser connection; each snapshot goes to all of them."""

    def __init__(self, send_timeout_s: float = 2.0) -> None:
        self.clients: set[WebSocket] = set()
        self.send_timeout_s = send_timeout_s

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.clients.discard(ws)

    async def _send(self, ws: WebSocket, text: str) -> bool:
        try:
            await asyncio.wait_for(ws.send_text(text), timeout=self.send_timeout_s)
            return True
        except Exception:                 # closed, broken or too slow: drop it
            return False

    async def broadcast(self, data: dict) -> None:
        if not self.clients:
            return
        text = json.dumps(data, separators=(",", ":"))
        clients = list(self.clients)
        results = await asyncio.gather(*(self._send(ws, text) for ws in clients))
        for ws, ok in zip(clients, results):
            if not ok:
                self.disconnect(ws)
                with contextlib.suppress(Exception):
                    await ws.close()

    async def close_all(self) -> None:
        for ws in list(self.clients):
            with contextlib.suppress(Exception):
                await ws.close(code=1001)       # going away
        self.clients.clear()


# ---------------------------------------------------------------- state
class SimState:
    """The running engine, the clock settings (paused, speed) and the loop task."""

    def __init__(self, settings: Settings, manager: ConnectionManager,
                 engine_factory: Callable[..., Any] | None, start_loop: bool) -> None:
        self.settings = settings
        self.manager = manager
        self.engine_factory = engine_factory
        self.start_loop = start_loop
        self.engine: Any = None
        self.strategy: str = settings.strategy
        self.paused: bool = False
        self.speed: float = settings.sim_speed
        self.task: asyncio.Task | None = None
        # One lock guards every access to the engine. Ticks and the handlers that read or write
        # the engine all run in worker threads (asyncio.to_thread) and take this lock, so the
        # engine never runs two operations at once and the event loop never waits on it.
        self.lock = threading.Lock()

    def build(self, strategy: str | None = None) -> None:
        self.strategy = strategy or self.settings.strategy
        self.engine = build_engine(self.settings, self.strategy, factory=self.engine_factory)

    def snapshot(self) -> dict:
        """The engine's snapshot plus the clock state the engine does not own. Call with the lock held."""
        snap = self.engine.snapshot()
        snap.update(sim_time=round(self.engine.now_s, 1), speed=self.speed,
                    paused=self.paused, strategy=self.strategy)
        return snap

    # --- thread-side operations: each takes the lock and is run with asyncio.to_thread
    def _tick_locked(self, step_s: float) -> None:
        with self.lock:
            self.engine.tick(step_s)

    def _snapshot_locked(self) -> dict:
        with self.lock:
            return self.snapshot()

    def _report_locked(self, lat: float, lon: float, kind: str, severity: int | None) -> int:
        with self.lock:
            return self.engine.report(lat, lon, kind, severity)

    def _jam_locked(self, lat: float, lon: float, factor: float, minutes: float) -> None:
        with self.lock:
            self.engine.add_jam(lat, lon, factor, minutes)

    def _build_locked(self, strategy: str) -> None:
        with self.lock:
            self.build(strategy)

    # --- async wrappers used by the event loop
    async def snapshot_async(self) -> dict:
        return await asyncio.to_thread(self._snapshot_locked)

    async def start(self) -> None:
        if self.start_loop and self.task is None:
            self.task = asyncio.create_task(self._loop())

    async def _loop(self) -> None:
        tick_s = self.settings.tick_real_s
        # engine.tick() is CPU-bound. Run it in a worker thread so the event loop keeps serving
        # WebSocket pings and HTTP requests; the lock keeps engine access serialised. One real
        # tick is advanced in slices of at most one default-speed tick of simulated time
        # (sim_speed * tick_real_s, 10 s with the defaults), so the lock is released between
        # slices and a handler never waits for a whole high-speed tick. This changes how finely
        # time is stepped, not the rules the engine applies.
        chunk_sim_s = self.settings.sim_speed * tick_s
        try:
            while True:
                await asyncio.sleep(tick_s)
                if self.paused:
                    # Time stands still, but clients still need the paused flag so the
                    # page can offer Start again.
                    await self.manager.broadcast(await self.snapshot_async())
                    continue
                remaining = self.speed * tick_s
                while remaining > 1e-9:
                    step = min(remaining, chunk_sim_s)
                    await asyncio.to_thread(self._tick_locked, step)
                    remaining -= step
                await self.manager.broadcast(await self.snapshot_async())
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("engine loop stopped with an error")

    async def stop(self) -> None:
        if self.task is not None:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
            self.task = None

    async def switch_strategy(self, strategy: str) -> None:
        """Start a fresh run with another strategy, keeping speed and paused state."""
        await self.stop()
        await asyncio.to_thread(self._build_locked, strategy)
        await self.start()


# ---------------------------------------------------------------- app factory
def create_app(settings: Settings | None = None,
               engine_factory: Callable[..., Any] | None = None,
               start_loop: bool = True) -> FastAPI:
    """Build the app. Tests pass start_loop=False and drive engine.tick() themselves."""
    settings = settings or get_settings()
    manager = ConnectionManager(settings.broadcast_timeout_s)
    state = SimState(settings, manager, engine_factory, start_loop)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        state.build()
        await state.start()
        try:
            yield
        finally:
            await state.stop()
            await manager.close_all()

    app = FastAPI(title="Emergency Dispatch Simulator API", version="1.0.0", lifespan=lifespan)
    app.state.sim = state
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins),
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    def engine() -> Any:
        if state.engine is None:
            raise HTTPException(503, "engine not started")
        return state.engine

    @app.get("/health")
    async def health() -> dict:
        snap = await state.snapshot_async()
        return {"ok": True, "engine": snap.get("engine", settings.engine),
                "sim_time": snap["sim_time"], "clients": len(manager.clients)}

    @app.get("/units")
    async def units() -> list[dict]:
        engine()
        return (await state.snapshot_async())["units"]

    @app.get("/incidents")
    async def incidents() -> list[dict]:
        engine()
        return (await state.snapshot_async())["incidents"]

    @app.get("/kpis")
    async def kpis() -> dict:
        engine()
        return (await state.snapshot_async())["kpis"]

    @app.get("/results")
    async def results() -> list[dict]:
        # The DB query is blocking; run it in a thread so ticks keep flowing.
        from app.adapters.results_db import ResultsConfigError, ResultsDbError
        try:
            return await asyncio.to_thread(results_from_settings, settings)
        except ResultsConfigError as e:
            # Missing or invalid configuration: the service is not set up to answer.
            raise HTTPException(status_code=503, detail=f"Results are not configured: {e}") from e
        except ResultsDbError as e:
            # Configured, but the database or query failed at runtime.
            raise HTTPException(status_code=500, detail=f"Results query failed: {e}") from e

    @app.get("/hotspots")
    async def hotspots() -> dict:
        path = settings.data_dir / "hotspots.geojson"
        if not path.exists():
            return {"type": "FeatureCollection", "features": []}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise HTTPException(500, f"hotspots.geojson is unreadable: {exc}") from exc
        if data.get("type") != "FeatureCollection":
            raise HTTPException(500, "hotspots.geojson is not a FeatureCollection")
        return data

    @app.get("/facilities")
    async def facilities() -> dict:
        # Reference layer from OpenStreetMap (hospitals, police and fire stations). These are not the
        # operational stations in stations.csv and are not dispatch bases.
        path = settings.data_dir / "facilities_osm.geojson"
        if not path.exists():
            return {"type": "FeatureCollection", "features": []}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise HTTPException(500, f"facilities_osm.geojson is unreadable: {exc}") from exc
        if data.get("type") != "FeatureCollection":
            raise HTTPException(500, "facilities_osm.geojson is not a FeatureCollection")
        return data

    @app.get("/signal-timings")
    async def signal_timings() -> dict:
        # Read-only transcriptions from the OpenCity PDFs. Kept apart from the simulated signal state.
        from app.signal_timings import load_signal_timings
        try:
            return load_signal_timings(settings.data_dir)
        except (OSError, ValueError, KeyError) as exc:
            raise HTTPException(500, f"signal timings are unreadable: {exc}") from exc

    @app.post("/control")
    async def control(body: ControlIn) -> dict:
        engine()
        if body.action == "start":
            state.paused = False
        elif body.action == "pause":
            state.paused = True
        elif body.action == "speed":
            if not 0 < body.speed <= 600:
                raise HTTPException(422, "speed must be in (0, 600] sim seconds per real second")
            state.speed = float(body.speed)
        else:
            await state.switch_strategy(body.strategy)
        return {"ok": True}

    @app.post("/incidents", status_code=201)
    async def add_incident(body: IncidentIn) -> dict:
        try:
            engine()
            new_id = await asyncio.to_thread(state._report_locked, body.lat, body.lon, body.type, body.severity)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"ok": True, "id": new_id}

    @app.post("/jams", status_code=201)
    async def add_jam(body: JamIn) -> dict:
        try:
            engine()
            await asyncio.to_thread(state._jam_locked, body.lat, body.lon, body.factor, body.minutes)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return {"ok": True}

    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket) -> None:
        await manager.connect(ws)
        try:
            await ws.send_json(await state.snapshot_async())   # something to draw straight away
            while True:
                await ws.receive_text()            # keeps the connection open
        except (WebSocketDisconnect, HTTPException):
            pass
        finally:
            manager.disconnect(ws)

    return app


app = create_app()
