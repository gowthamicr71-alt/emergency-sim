# backend/scripts/train_eta_city_wide.py   (owner: Macario, using Gowthami's trips)
"""Train and compare ETA models on the CITY-WIDE real-engine trips only.

    python scripts/train_eta_city_wide.py --trips <path to city-wide trips.csv> --out models/eta_city_wide

Input: the city-wide trips written by Ryan's engine (Gowthami's run_real_engine / ETA generator).
The legacy station-area file (data/real_engine/trips.csv) is never read by this script.

Rules applied here:
- Only features known at dispatch time are used (route length, junction count, hour, mean congestion,
  A* estimate, Ryan's planned drive time, unit type). arrived_at and actual_eta_s are targets only.
- Constant columns (is_weekend, n_signals in this data) are reported and excluded, not used.
- Naive trips have no route features (no A* estimate is recorded for them), so the models are trained on
  trips that have them. The number of excluded rows is reported.
- Grouped by simulation seed: 5-fold GroupKFold cross-validation, plus a held-out test set of whole seeds.
- Baselines: Ryan's planned drive time (engine estimate) and the A* estimate alone.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from pathlib import Path

import numpy as np
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold

UNIT_TYPES = ("ambulance", "fire_engine", "patrol_car")
BASE_FEATURES = ("route_km", "n_junctions", "hour", "mean_congestion", "astar_eta_s")
VARIANT_FEATURES = BASE_FEATURES + ("planned_drive_s",)   # planned drive = Ryan's dispatch estimate
TEST_SEEDS = {7, 8}                                        # held out as whole seeds


def load(path: Path):
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    usable, excluded = [], {"no_route_features": 0, "missing_value": 0}
    for r in rows:
        if not r.get("astar_eta_s"):
            excluded["no_route_features"] += 1
            continue
        try:
            rec = {k: float(r[k]) for k in ("route_km", "n_junctions", "hour", "mean_congestion",
                                             "astar_eta_s", "planned_drive_s", "actual_eta_s")}
        except (TypeError, ValueError):
            excluded["missing_value"] += 1
            continue
        if not all(math.isfinite(v) for v in rec.values()):
            excluded["missing_value"] += 1
            continue
        rec["seed"] = int(r["seed"])
        rec["rate"] = float(r["rate_per_hour"])
        rec["strategy"] = r["strategy"]
        rec["unit_type"] = r["unit_type"]
        usable.append(rec)
    return rows, usable, excluded


def matrix(rows, features):
    X = []
    for r in rows:
        x = [r[f] for f in features]
        x += [1.0 if r["unit_type"] == u else 0.0 for u in UNIT_TYPES]
        X.append(x)
    return np.asarray(X, dtype=float)


def metrics(actual, pred):
    return {"mae_s": float(mean_absolute_error(actual, pred)),
            "rmse_s": float(math.sqrt(mean_squared_error(actual, pred))),
            "r2": float(r2_score(actual, pred))}


def models():
    return {
        "linear_regression": lambda: LinearRegression(),
        "random_forest": lambda: RandomForestRegressor(n_estimators=300, min_samples_leaf=5, random_state=1, n_jobs=1),
        "gradient_boosting": lambda: GradientBoostingRegressor(n_estimators=300, max_depth=3, learning_rate=0.05,
                                                               random_state=1),
    }


def run(rows, features, target_mode):
    """target_mode: 'eta' predicts actual ETA; 'correction' predicts actual - planned drive."""
    seeds = np.asarray([r["seed"] for r in rows])
    actual = np.asarray([r["actual_eta_s"] for r in rows])
    engine = np.asarray([r["planned_drive_s"] for r in rows])
    X = matrix(rows, features)
    y = actual if target_mode == "eta" else actual - engine
    # Convert predictions back to ETA seconds for the rows they belong to (idx selects those rows).
    def to_eta(p, idx):
        return p if target_mode == "eta" else p + engine[idx]

    tr_mask = np.asarray([s not in TEST_SEEDS for s in seeds])
    te_mask = ~tr_mask
    out = {}
    for name, make in models().items():
        cv_pred = np.zeros_like(actual)
        for tr, te in GroupKFold(n_splits=5).split(X, y, groups=seeds):
            m = make().fit(X[tr], y[tr])
            cv_pred[te] = to_eta(m.predict(X[te]), te)
        cv_folds = [metrics(actual[te], cv_pred[te]) for _, te in GroupKFold(n_splits=5).split(X, y, groups=seeds)]
        m = make().fit(X[tr_mask], y[tr_mask])
        test_pred = to_eta(m.predict(X[te_mask]), np.flatnonzero(te_mask))
        out[name] = {"cv_pooled": metrics(actual, cv_pred),
                     "cv_fold_mae_mean": statistics.fmean(f["mae_s"] for f in cv_folds),
                     "cv_fold_mae_sd": statistics.pstdev(f["mae_s"] for f in cv_folds),
                     "test_holdout_seeds": metrics(actual[te_mask], test_pred)}
        if name == "linear_regression":
            out[name]["coefficients"] = dict(zip(list(features) + [f"unit_{u}" for u in UNIT_TYPES],
                                                 [float(c) for c in m.coef_]))
        out[name]["_model"] = m
    return out, tr_mask, te_mask, actual, engine


def baselines(rows, tr_mask, te_mask):
    actual = np.asarray([r["actual_eta_s"] for r in rows])
    engine = np.asarray([r["planned_drive_s"] for r in rows])
    astar = np.asarray([r["astar_eta_s"] for r in rows])
    return {
        "engine_planned_drive": {"all_trips": metrics(actual, engine),
                                 "test_holdout_seeds": metrics(actual[te_mask], engine[te_mask])},
        "astar_only": {"all_trips": metrics(actual, astar),
                       "test_holdout_seeds": metrics(actual[te_mask], astar[te_mask])},
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trips", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()

    raw_rows, rows, excluded = load(args.trips)
    seeds = sorted({r["seed"] for r in rows})
    const = {c: len({r[c] for r in raw_rows if r.get(c) not in (None, "")}) for c in ("is_weekend", "n_signals")
             if raw_rows and c in raw_rows[0]}

    base_res, tr_mask, te_mask, _, _ = run(rows, BASE_FEATURES, "eta")
    var_res, *_ = run(rows, VARIANT_FEATURES, "eta")
    var_corr_res, *_ = run(rows, VARIANT_FEATURES, "correction")
    base = baselines(rows, tr_mask, te_mask)

    def strip(d):
        return {k: {kk: vv for kk, vv in v.items() if not kk.startswith("_")} for k, v in d.items()}

    summary = {
        "trips_file": str(args.trips),
        "raw_rows": len(raw_rows), "usable_rows": len(rows), "excluded": excluded,
        "seeds": seeds, "test_seeds": sorted(TEST_SEEDS), "train_rows": int(tr_mask.sum()),
        "test_rows": int(te_mask.sum()),
        "constant_columns_excluded": {k: {"distinct_values": v} for k, v in const.items()},
        "baselines": base,
        "models_dispatch_features": strip(base_res),
        "models_with_planned_drive_feature_eta_target": strip(var_res),
        "models_with_planned_drive_feature_correction_target": strip(var_corr_res),
        "notes": ["Targets and metrics are in seconds of ETA (actual_eta_s).",
                  "Test set = whole seeds 7 and 8, never seen in training.",
                  "CV = 5-fold GroupKFold by seed over all usable rows."],
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "eta_city_wide_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({"usable_rows": len(rows), "excluded": excluded, "baselines": base}, indent=2))
    for label, res in (("dispatch features", base_res), ("+planned drive, eta target", var_res),
                       ("+planned drive, correction target", var_corr_res)):
        print(f"\n[{label}]")
        for name, v in res.items():
            print(f"  {name:18} CV MAE {v['cv_pooled']['mae_s']:7.2f}  RMSE {v['cv_pooled']['rmse_s']:8.2f}  R2 {v['cv_pooled']['r2']:6.3f}"
                  f" | holdout MAE {v['test_holdout_seeds']['mae_s']:7.2f} RMSE {v['test_holdout_seeds']['rmse_s']:8.2f} R2 {v['test_holdout_seeds']['r2']:6.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
