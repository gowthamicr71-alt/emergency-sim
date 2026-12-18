# backend/tests/test_ml.py   (owner: Gowthami)
"""Feature construction, A* fallback and batch/single prediction equivalence."""
import math

import numpy as np
import pytest

from app.ml import predict as P


def _row(**over):
    base = {"route_km": 3.2, "n_junctions": 4, "hour": 8, "is_weekend": 0,
            "mean_congestion": 1.1, "n_signals": 2, "astar_eta_s": 420.0, "unit_type": "ambulance"}
    base.update(over)
    return base


def test_feature_order_is_fixed():
    assert P.FEATURE_COLUMNS[:len(P.NUMERIC_FEATURES)] == P.NUMERIC_FEATURES
    assert P.FEATURE_COLUMNS[-1].startswith("unit_type_")


def test_make_features_one_hot_unit_type():
    vec = P.make_features(_row(unit_type="ambulance"))
    assert len(vec) == len(P.FEATURE_COLUMNS)
    onehot = vec[len(P.NUMERIC_FEATURES):]
    assert sum(onehot) == 1.0


def test_make_features_rejects_missing_value():
    row = _row()
    del row["route_km"]
    with pytest.raises(P.FeatureError):
        P.make_features(row)


def test_make_features_rejects_nan():
    with pytest.raises(P.FeatureError):
        P.make_features(_row(mean_congestion=math.nan))


def test_make_features_rejects_unknown_unit_type():
    with pytest.raises(P.FeatureError):
        P.make_features(_row(unit_type="helicopter"))


def test_predict_falls_back_to_astar_when_no_model(monkeypatch):
    monkeypatch.setattr(P, "load_model", lambda *a, **k: None)
    assert P.predict_eta(_row(astar_eta_s=420.0)) == 420.0


def test_predict_falls_back_on_bad_input(monkeypatch):
    class Boom:
        def predict(self, x):
            raise AssertionError("should not be called for bad input")
    monkeypatch.setattr(P, "load_model", lambda *a, **k: Boom())
    assert P.predict_eta(_row(mean_congestion=math.nan)) == 420.0


class _ConstantCorrection:
    def predict(self, X):
        return np.full(len(X), 30.0)


def test_predict_adds_correction_to_astar(monkeypatch):
    monkeypatch.setattr(P, "load_model", lambda *a, **k: _ConstantCorrection())
    assert P.predict_eta(_row(astar_eta_s=420.0)) == pytest.approx(450.0)


def test_batch_matches_single_predictions(monkeypatch):
    class Linear:
        def predict(self, X):
            return X[:, 0] * 2.0 + X[:, 6] * 0.1   # uses route_km and astar_eta_s columns
    monkeypatch.setattr(P, "load_model", lambda *a, **k: Linear())
    rows = [_row(route_km=r, astar_eta_s=a) for r, a in [(1.0, 100.0), (2.5, 300.0), (4.0, 50.0)]]
    single = [P.predict_eta(r) for r in rows]
    batch = P.predict_eta_many(rows)
    assert np.allclose(batch, single)


def test_batch_with_bad_row_uses_astar_for_that_row(monkeypatch):
    monkeypatch.setattr(P, "load_model", lambda *a, **k: _ConstantCorrection())
    rows = [_row(astar_eta_s=100.0), _row(astar_eta_s=200.0, mean_congestion=math.nan)]
    out = P.predict_eta_many(rows)
    assert out[0] == pytest.approx(130.0)
    assert out[1] == pytest.approx(200.0)
