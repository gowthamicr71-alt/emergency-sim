# backend/app/adapters/engine_adapter.py   (owner: Macario)
"""Choose and build the engine, and fetch strategy results, from settings.

ENGINE=fake                         -> app.fake_engine.build_engine (default, no other code needed)
ENGINE=ryan                         -> Ryan's SimulationEngine, loaded from RYAN_REPO
                                       (app/adapters/ryan_engine.py)
ENGINE=package.module:function      -> any other factory with the same keyword arguments

RESULTS_SOURCE=none                 -> /results returns []
RESULTS_SOURCE=app.db.crud:kpis_by_strategy -> Gowthami's SQL query

Both use "package.module:function" so nothing here imports teammates' code directly.
"""
from __future__ import annotations

import importlib
import logging
from typing import Any, Callable

from app.adapters.contracts import STRATEGIES, check_engine
from app.config import Settings

log = logging.getLogger(__name__)


def load_callable(spec: str) -> Callable[..., Any]:
    """Import "package.module:function" and return the function."""
    module_name, sep, attr = spec.partition(":")
    if not sep or not module_name or not attr:
        raise ValueError(f"expected 'package.module:function', got {spec!r}")
    module = importlib.import_module(module_name)
    try:
        fn = getattr(module, attr)
    except AttributeError:
        raise ValueError(f"{module_name} has no attribute {attr!r}") from None
    if not callable(fn):
        raise ValueError(f"{spec} is not callable")
    return fn


def engine_factory_from_settings(settings: Settings) -> Callable[..., Any]:
    if settings.engine == "fake":
        from app import fake_engine
        return fake_engine.build_engine
    if settings.engine == "ryan":
        from app.adapters.ryan_engine import build_ryan_engine
        return build_ryan_engine
    return load_callable(settings.engine)


def build_engine(settings: Settings, strategy: str | None = None,
                 factory: Callable[..., Any] | None = None) -> Any:
    """Build an engine with the contract's keyword arguments and check it meets the contract."""
    strategy = strategy or settings.strategy
    if strategy not in STRATEGIES:
        raise ValueError(f"strategy must be one of {STRATEGIES}, got {strategy!r}")
    factory = factory or engine_factory_from_settings(settings)
    kwargs: dict[str, Any] = dict(strategy=strategy, seed=settings.seed, db=False,
                                  rate_per_hour=settings.rate_per_hour,
                                  start_hour=settings.start_hour,
                                  day_type=settings.day_type, use_ml=False)
    if settings.engine == "fake" and factory.__module__ == "app.fake_engine":
        kwargs.update(data_dir=settings.data_dir, tick_real_s=settings.tick_real_s)
    if settings.engine == "ryan":
        kwargs.update(ryan_repo=settings.ryan_repo, stations_csv=settings.stations_csv,
                      smart_shortlist=settings.smart_shortlist)
    engine = factory(**kwargs)
    check_engine(engine)
    return engine


def results_from_settings(settings: Settings) -> list[dict]:
    """Per-strategy KPI rows for /results.

    RESULTS_SOURCE=none returns []. RESULTS_SOURCE=gowthami reads Gowthami's database KPIs
    (app/adapters/results_db.py). Any failure raises ResultsDbError so the page can show an error
    state instead of pretending there are no runs.
    """
    if settings.results_source == "none":
        return []
    if settings.results_source == "gowthami":
        from app.adapters.results_db import ResultsDbError, kpis_from_gowthami
        try:
            return kpis_from_gowthami()
        except ResultsDbError:
            log.exception("results from Gowthami's database failed")
            raise
    from app.adapters.results_db import ResultsConfigError, ResultsDbError
    try:
        source = load_callable(settings.results_source)
    except Exception as e:                  # bad RESULTS_SOURCE string or import error: configuration
        log.exception("results source %s could not be loaded", settings.results_source)
        raise ResultsConfigError(f"RESULTS_SOURCE could not be loaded: {e}") from e
    try:
        rows = source()
    except Exception as e:                  # database down, not migrated, query error: runtime failure
        log.exception("results source %s failed", settings.results_source)
        raise ResultsDbError(str(e)) from e
    return [dict(r) for r in rows]
