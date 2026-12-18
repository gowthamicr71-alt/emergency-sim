# backend/app/ml/predict.py   (owner: Gowthami)
"""Predict travel time (ETA) for a dispatch.

The model predicts the CORRECTION to the A* estimate, not the ETA itself:

    correction_s = actual_eta_s - astar_eta_s
    predicted_eta_s = astar_eta_s + predicted_correction_s

Predicting the correction keeps the A* estimate as the baseline, so the model only has to
learn what A* misses (congestion, signals, unit type). If the model is missing, broken or
given bad input, `predict_eta` returns the A* value unchanged.

Feature order is fixed by FEATURE_COLUMNS. Training (train_eta.py) and prediction both build
rows through make_features(), so the order cannot drift between them.
"""
from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path
from typing import Mapping, Sequence

import numpy as np

from app.sim.entities import VEHICLE_CLASSES

MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "eta.joblib"
UNIT_TYPE_CODES: tuple[str, ...] = tuple(VEHICLE_CLASSES)
NUMERIC_FEATURES: tuple[str, ...] = (
    "route_km", "n_junctions", "hour", "is_weekend",
    "mean_congestion", "n_signals", "astar_eta_s",
)
FEATURE_COLUMNS: tuple[str, ...] = NUMERIC_FEATURES + tuple(
    f"unit_type_{code}" for code in UNIT_TYPE_CODES)
TARGET = "correction_s"


class FeatureError(ValueError):
    """A feature is missing, not a number, or not finite."""


def make_features(row: Mapping) -> list[float]:
    """One feature row, in FEATURE_COLUMNS order. Raises FeatureError on bad input."""
    values: list[float] = []
    for name in NUMERIC_FEATURES:
        if name not in row or row[name] is None:
            raise FeatureError(f"missing feature {name}")
        try:
            x = float(row[name])
        except (TypeError, ValueError) as exc:
            raise FeatureError(f"feature {name} is not a number: {row[name]!r}") from exc
        if not math.isfinite(x):
            raise FeatureError(f"feature {name} is not finite: {x}")
        values.append(x)
    unit_type = row.get("unit_type")
    if unit_type not in UNIT_TYPE_CODES:
        raise FeatureError(f"unknown unit_type {unit_type!r}")
    values.extend(1.0 if unit_type == code else 0.0 for code in UNIT_TYPE_CODES)
    return values


def feature_matrix(rows: Sequence[Mapping]) -> np.ndarray:
    """Matrix of shape (n, len(FEATURE_COLUMNS)) built row by row with make_features."""
    if not rows:
        return np.empty((0, len(FEATURE_COLUMNS)))
    return np.asarray([make_features(r) for r in rows], dtype=float)


@lru_cache(maxsize=1)
def load_model(path: str | None = None):
    """Load the saved bundle {'model', 'features', 'target'}; None if it is absent or unreadable."""
    import joblib
    p = Path(path) if path else MODEL_PATH
    if not p.exists():
        return None
    bundle = joblib.load(p)
    if tuple(bundle.get("features", ())) != FEATURE_COLUMNS or bundle.get("target") != TARGET:
        raise RuntimeError("saved model was trained on different features; retrain with train_eta.py")
    return bundle["model"]


def clear_model_cache() -> None:
    """Call after retraining so the next prediction loads the new file."""
    load_model.cache_clear()


def predict_eta(row: Mapping) -> float:
    """Predicted ETA in seconds. Falls back to the A* estimate when the model or input is unusable."""
    astar = float(row["astar_eta_s"])
    model = load_model()
    if model is None:
        return astar
    try:
        x = np.asarray([make_features(row)], dtype=float)
        correction = float(model.predict(x)[0])
    except (FeatureError, KeyError, TypeError, ValueError):
        return astar
    if not math.isfinite(correction):
        return astar
    return astar + correction


def predict_eta_many(rows: Sequence[Mapping]) -> np.ndarray:
    """Batch version of predict_eta. Gives the same numbers as calling predict_eta per row."""
    astar = np.asarray([float(r["astar_eta_s"]) for r in rows], dtype=float)
    model = load_model()
    if model is None or not rows:
        return astar
    out = astar.copy()
    usable = []
    feats = []
    for i, r in enumerate(rows):
        try:
            feats.append(make_features(r))
            usable.append(i)
        except FeatureError:
            pass
    if usable:
        corrections = np.asarray(model.predict(np.asarray(feats, dtype=float)), dtype=float)
        for i, c in zip(usable, corrections):
            if math.isfinite(c):
                out[i] = astar[i] + c
    return out
