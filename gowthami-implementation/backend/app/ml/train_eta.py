# backend/app/ml/train_eta.py   (owner: Gowthami)
"""Train the ETA correction model from the real-engine trips.

    python -m app.ml.train_eta            (from backend/)

Input: data/real_engine/trips.csv, written by scripts/run_real_engine.py from Ryan's engine.

What it does
  1. Reads completed trips (rows with a real actual_eta_s). Drops rows with missing values.
  2. Target = actual_eta_s - astar_eta_s (the correction; see predict.py).
  3. Holds out 20 % of SEEDS (GroupShuffleSplit by seed) so no seed appears in both train and test.
  4. Compares LinearRegression, RandomForest and GradientBoosting with 5-fold GroupKFold CV
     on the training seeds only. The test split is not used to choose the model.
  5. Refits the chosen model on all training seeds, reports test metrics, saves models/eta.joblib.
  6. Checks the normal-equation and gradient-descent maths against sklearn (linear_math.py).

Baselines reported:
  astar_only       the unscaled A* route time (astar_eta_s), as in the earlier comparison
  engine_estimate  Ryan's own dispatch estimate (baseline_eta_s = planned drive time), which is
                   the number the engine actually used to dispatch. This is the fair baseline.
Results describe Ryan's simulated map and incident mix (see data/real_engine/provenance.json),
not measured ambulance travel times.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit

from app.ml import predict as P
from app.ml.linear_math import verify_against_sklearn

BACKEND = Path(__file__).resolve().parents[2]
TRIPS_CSV = BACKEND / "data" / "real_engine" / "trips.csv"
MODEL_DIR = BACKEND / "models"
MODEL_FILE = MODEL_DIR / "eta.joblib"
COMPARISON_CSV = MODEL_DIR / "model_comparison.csv"
METRICS_JSON = MODEL_DIR / "eta_metrics.json"
MIN_ROWS = 50
RANDOM_STATE = 1


def load_trips(path: Path = TRIPS_CSV) -> list[dict]:
    """Completed trips with every feature and the actual ETA present."""
    if not path.exists():
        raise FileNotFoundError(f"{path} not found; run scripts/run_headless.py first")
    rows = []
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if not r.get("actual_eta_s"):
                continue
            try:
                row = dict(r)
                row["actual_eta_s"] = float(r["actual_eta_s"])
                row["astar_eta_s"] = float(r["astar_eta_s"])
                for name in P.NUMERIC_FEATURES:
                    row[name] = float(r[name])
                P.make_features(row)
            except (ValueError, KeyError, P.FeatureError):
                continue
            if math.isfinite(row["actual_eta_s"]) and math.isfinite(row["astar_eta_s"]):
                rows.append(row)
    return rows


def _arrays(rows: list[dict]):
    X = P.feature_matrix(rows)
    astar = np.asarray([r["astar_eta_s"] for r in rows], dtype=float)
    actual = np.asarray([r["actual_eta_s"] for r in rows], dtype=float)
    groups = np.asarray([int(float(r["seed"])) for r in rows])
    return X, astar, actual, groups, actual - astar


def _candidates():
    return {
        "linear_regression": LinearRegression(),
        "random_forest": RandomForestRegressor(n_estimators=200, min_samples_leaf=5,
                                               random_state=RANDOM_STATE, n_jobs=1),
        "gradient_boosting": GradientBoostingRegressor(random_state=RANDOM_STATE),
    }


def _eta_metrics(actual, predicted) -> dict:
    return {
        "mae_s": float(mean_absolute_error(actual, predicted)),
        "rmse_s": float(math.sqrt(mean_squared_error(actual, predicted))),
        "r2": float(r2_score(actual, predicted)) if len(actual) > 1 else math.nan,
    }


def train(trips_path: Path = TRIPS_CSV, model_path: Path = MODEL_FILE) -> dict:
    rows = load_trips(trips_path)
    if len(rows) < MIN_ROWS:
        raise SystemExit(f"only {len(rows)} usable trips; need at least {MIN_ROWS}. Nothing saved.")
    X, astar, actual, groups, y = _arrays(rows)
    engine_est = None
    if all(r.get("baseline_eta_s") for r in rows):
        engine_est = np.asarray([float(r["baseline_eta_s"]) for r in rows], dtype=float)

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=RANDOM_STATE)
    tr, te = next(splitter.split(X, y, groups))
    n_groups_train = len(set(groups[tr]))
    if n_groups_train < 5:
        raise SystemExit("too few seeds in the training split for 5-fold GroupKFold")

    # Model choice: grouped CV on training seeds only.
    gkf = GroupKFold(n_splits=5)
    cv_rows = []
    for name in _candidates():
        fold_mae = []
        for a, b in gkf.split(X[tr], y[tr], groups[tr]):
            est_fold = _candidates()[name]
            est_fold.fit(X[tr][a], y[tr][a])
            pred_eta = astar[tr][b] + est_fold.predict(X[tr][b])
            fold_mae.append(mean_absolute_error(actual[tr][b], pred_eta))
        cv_rows.append({"model": name, "cv_mae_s_mean": float(np.mean(fold_mae)),
                        "cv_mae_s_sd": float(np.std(fold_mae, ddof=1))})
    best = min(cv_rows, key=lambda r: r["cv_mae_s_mean"])["model"]

    # Test metrics: A* alone, and every candidate refit on the training split.
    test_rows = [{"model": "astar_only", "test_mae_s": float(mean_absolute_error(actual[te], astar[te])),
                  "test_rmse_s": float(math.sqrt(mean_squared_error(actual[te], astar[te]))),
                  "test_r2": float(r2_score(actual[te], astar[te]))}]
    if engine_est is not None:
        m = _eta_metrics(actual[te], engine_est[te])
        test_rows.append({"model": "engine_estimate", "test_mae_s": m["mae_s"],
                          "test_rmse_s": m["rmse_s"], "test_r2": m["r2"]})
    fitted = {}
    for name in _candidates():
        est = _candidates()[name]
        est.fit(X[tr], y[tr])
        fitted[name] = est
        m = _eta_metrics(actual[te], astar[te] + est.predict(X[te]))
        test_rows.append({"model": name, "test_mae_s": m["mae_s"], "test_rmse_s": m["rmse_s"],
                          "test_r2": m["r2"]})

    # Final model: chosen by CV, refit on ALL seeds so the saved model uses every trip.
    final = _candidates()[best]
    final.fit(X, y)
    model_path.parent.mkdir(parents=True, exist_ok=True)
    import joblib
    joblib.dump({"model": final, "features": list(P.FEATURE_COLUMNS), "target": P.TARGET,
                 "chosen": best, "n_trips": len(rows)}, model_path)
    P.clear_model_cache()

    # Sanity check: normal equation and gradient descent against sklearn on the numeric features.
    # Only columns that vary: a constant column (e.g. is_weekend when every trip is a weekday)
    # is collinear with the intercept, and the normal equation needs full column rank.
    numeric = X[tr][:, :len(P.NUMERIC_FEATURES)]
    varying = [j for j in range(numeric.shape[1]) if numeric[:, j].std() > 0]
    check = verify_against_sklearn(numeric[:, varying], y[tr])
    check_summary = {k: check[k] for k in ("max_abs_diff_ne_vs_sklearn", "max_abs_diff_gd_vs_sklearn")}

    # Write the comparison table and the metrics file.
    COMPARISON_CSV.parent.mkdir(parents=True, exist_ok=True)
    with COMPARISON_CSV.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["model", "cv_mae_s_mean", "cv_mae_s_sd",
                                                "test_mae_s", "test_rmse_s", "test_r2"])
        writer.writeheader()
        test_by = {r["model"]: r for r in test_rows}
        for cv in cv_rows:
            t = test_by[cv["model"]]
            writer.writerow({**cv, "test_mae_s": t["test_mae_s"], "test_rmse_s": t["test_rmse_s"],
                             "test_r2": t["test_r2"]})
        for name in ("astar_only", "engine_estimate"):
            if name not in test_by:
                continue
            t = test_by[name]
            writer.writerow({"model": name, "cv_mae_s_mean": "", "cv_mae_s_sd": "",
                             "test_mae_s": t["test_mae_s"], "test_rmse_s": t["test_rmse_s"],
                             "test_r2": t["test_r2"]})

    summary = {
        "data": "Ryan's SimulationEngine on the OSM map of the stations' area (see provenance.json)",
        "n_trips": len(rows), "n_seeds": int(len(set(groups))),
        "train_trips": int(len(tr)), "test_trips": int(len(te)),
        "chosen_model": best, "features": list(P.FEATURE_COLUMNS), "target": P.TARGET,
        "cv": cv_rows, "test": test_rows, "linear_math_check": check_summary,
        "model_file": str(model_path.relative_to(BACKEND)) if model_path.is_relative_to(BACKEND) else str(model_path),
    }
    METRICS_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> int:
    s = train()
    print(f"trips={s['n_trips']} seeds={s['n_seeds']} chosen={s['chosen_model']}")
    for r in s["test"]:
        print(r)
    print("linear maths check:", s["linear_math_check"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
