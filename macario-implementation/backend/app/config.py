"""Settings, read from environment variables when they are asked for (never at import time).

Every value has a default so the project runs with no .env file. See .env.example.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]          # macario-implementation/
FLEET_FILES = {"baseline": "stations.csv", "city": "stations_city.csv"}


def _float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ValueError(f"environment variable {name} must be a number, got {raw!r}") from exc


def _int(name: str, default: int) -> int:
    return int(_float(name, default))


@dataclass(frozen=True)
class Settings:
    """Everything the API and the fake engine need to know about their environment."""

    # "fake" uses app.fake_engine; "package.module:function" loads a real build_engine().
    engine: str = "fake"
    # "none" returns [] from /results; "package.module:function" calls e.g. crud.kpis_by_strategy.
    results_source: str = "none"
    # Folder that contains Ryan's core/ and sim/ (used when engine == "ryan").
    ryan_repo: str = ""
    data_dir: Path = PROJECT_ROOT / "data"
    cors_origins: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
    tick_real_s: float = 1.0          # real seconds between ticks
    sim_speed: float = 10.0           # simulated seconds per real second
    strategy: str = "smart"
    seed: int = 1
    rate_per_hour: float = 6.0
    start_hour: int = 8
    day_type: str = "weekday"
    broadcast_timeout_s: float = 2.0  # a client that can't take a snapshot this fast is dropped
    # Which stations Ryan's engine loads: "baseline" = data/stations.csv (9 stations, 18 units),
    # "city" = data/stations_city.csv (every OSM police and fire station and the kept hospitals, 1 unit each).
    fleet: str = "baseline"
    # Smart dispatch compares route times for only this many nearest idle units (straight line); 0 = all.
    smart_shortlist: int = 10

    @property
    def stations_csv(self) -> Path:
        return self.data_dir / FLEET_FILES[self.fleet]


def get_settings() -> Settings:
    """Build Settings from the current environment."""
    origins = os.getenv("CORS_ORIGINS")
    return Settings(
        engine=os.getenv("ENGINE", "fake").strip() or "fake",
        results_source=os.getenv("RESULTS_SOURCE", "none").strip() or "none",
        ryan_repo=os.getenv("RYAN_REPO", "").strip(),
        data_dir=Path(os.getenv("DATA_DIR", str(PROJECT_ROOT / "data"))),
        cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip())
        if origins else Settings.cors_origins,
        tick_real_s=_float("TICK_REAL_S", 1.0),
        sim_speed=_float("SIM_SPEED", 10.0),
        strategy=os.getenv("STRATEGY", "smart"),
        seed=_int("SEED", 1),
        rate_per_hour=_float("RATE_PER_HOUR", 6.0),
        start_hour=_int("START_HOUR", 8),
        day_type=os.getenv("DAY_TYPE", "weekday"),
        broadcast_timeout_s=_float("BROADCAST_TIMEOUT_S", 2.0),
        fleet=_fleet(),
        smart_shortlist=_int("SMART_SHORTLIST", 10),
    )


def _fleet() -> str:
    raw = (os.getenv("FLEET") or "baseline").strip().lower()
    if raw not in FLEET_FILES:
        raise ValueError(f"environment variable FLEET must be one of {sorted(FLEET_FILES)}, got {raw!r}")
    return raw
