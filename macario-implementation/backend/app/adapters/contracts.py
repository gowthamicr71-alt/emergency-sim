# backend/app/adapters/contracts.py   (owner: Macario)
"""What the API server needs from an engine, written down as a Protocol.

It follows Ryan's real SimulationEngine (sim/engine.py): the server drives time with
tick(dt), reads state with snapshot(), and reads results with records() and
response_times(). Pause, resume and speed are NOT engine methods: Ryan keeps them in his
SimulationClock, so the server keeps them too.

Two engines meet this contract:
  * FakeEngine (app/fake_engine.py), a development stand-in on a synthetic grid;
  * RyanEngineAdapter (app/adapters/ryan_engine.py), which wraps Ryan's SimulationEngine.
"""
from __future__ import annotations

from typing import Any, Protocol, runtime_checkable

STRATEGIES: tuple[str, ...] = ("naive", "smart")

# Methods and attributes the server relies on. Ryan's own names are used where he has them.
REQUIRED_ENGINE_METHODS: tuple[str, ...] = (
    "tick", "snapshot", "report", "add_jam", "records", "response_times",
)
REQUIRED_ENGINE_ATTRIBUTES: tuple[str, ...] = ("now_s",)


@runtime_checkable
class EngineProtocol(Protocol):
    now_s: float

    def tick(self, dt: float) -> None: ...
    def snapshot(self) -> dict: ...
    def report(self, lat: float, lon: float, type_name: str = "cardiac",
               severity: int | None = None) -> int: ...
    def add_jam(self, lat: float, lon: float, factor: float = 4.0,
                minutes: float = 15) -> Any: ...
    def records(self) -> list: ...
    def response_times(self) -> list[float]: ...


class EngineContractError(TypeError):
    """An engine object is missing something the server relies on."""


def check_engine(engine: object) -> None:
    """Raise EngineContractError listing everything the engine is missing."""
    missing = [m for m in REQUIRED_ENGINE_METHODS if not callable(getattr(engine, m, None))]
    missing += [a for a in REQUIRED_ENGINE_ATTRIBUTES if not hasattr(engine, a)]
    if missing:
        raise EngineContractError(
            f"{type(engine).__name__} does not meet the engine contract; missing: {missing}")
