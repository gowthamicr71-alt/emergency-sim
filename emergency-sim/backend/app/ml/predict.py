# backend/app/ml/predict.py
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

MODEL_PATH = Path(__file__).parent / "models" / "eta.joblib"
NUMERIC = ["route_km", "n_junctions", "hour", "is_weekend", "mean_congestion", "n_signals",
           "astar_eta_s"]

def make_features(df):
    """Same columns, same order, for training and for prediction."""
    X = df[NUMERIC].astype(float).copy()
    X["hour_sin"] = np.sin(2 * np.pi * X["hour"] / 24)     # 23:00 and 00:00 are neighbours
    X["hour_cos"] = np.cos(2 * np.pi * X["hour"] / 24)
    for u in ("fire_engine", "patrol_car"):                # ambulance is the base case
        X["unit_" + u] = (df["unit_type"] == u).astype(float)
    return X

@lru_cache(maxsize=1)
def _model():
    return joblib.load(MODEL_PATH)

def predict_eta(features: dict) -> float:
    """A*'s estimate plus the learned correction, in seconds."""
    X = make_features(pd.DataFrame([features]))
    return float(features["astar_eta_s"] + _model().predict(X)[0])

def predict_eta_many(rows: list[dict]) -> list[float]:
    """Faster when the dispatcher scores many candidates at once."""
    df = pd.DataFrame(rows)
    return [float(a + c) for a, c in zip(df["astar_eta_s"], _model().predict(make_features(df)))]
