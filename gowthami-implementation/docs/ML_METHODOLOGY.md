# ETA model methodology

Code: `backend/app/ml/` (`linear_math.py`, `predict.py`, `train_eta.py`, `hotspots.py`).
Output: `backend/models/eta.joblib`, `backend/models/eta_metrics.json`, `backend/models/model_comparison.csv`.

## Data

`backend/data/trips.csv`, written by `scripts/run_headless.py dataset`: 2190 completed trips from
30 seeds × 3 blocks (00:00 weekday, 12:00 weekday, 06:00 weekend) × 2 strategies. Each block is 728–734 trips.
**This is synthetic data from the development fake engine.** Results describe that simulation, not real
ambulance travel. The file has a `data_source` column that says so.

## Target: the correction, not the ETA

`correction_s = actual_eta_s − astar_eta_s`. The prediction is
`predicted_eta_s = astar_eta_s + predicted_correction_s`. A* is the baseline; the model learns only
what A* misses. If the model is absent or the input is bad, the prediction is the A* value.

## Features (fixed order, `FEATURE_COLUMNS`)

`route_km`, `n_junctions`, `hour`, `is_weekend`, `mean_congestion`, `n_signals`, `astar_eta_s`, then
one-hot unit type (`unit_type_ambulance`, `unit_type_fire_engine`, `unit_type_patrol_car`). Only facts
known at dispatch time are used. Training and prediction both build rows with `make_features()`.

## Split and model choice

1. `GroupShuffleSplit` by seed, 80/20. No seed appears in both training and test sets.
2. Candidates: LinearRegression, RandomForest (200 trees, min leaf 5), GradientBoosting.
3. Choice by 5-fold `GroupKFold` CV **on training seeds only**. The test set is not used to choose.
4. Refit the chosen model on all seeds and save it with the feature list and target name. `load_model`
   refuses a file whose features or target differ from the code.

## Results (synthetic data, one run)

Cross-validation chose **gradient boosting** (lowest mean CV MAE, 3.10 s). On the held-out test seeds
random forest has the lowest error. Both are reported; the choice was made on CV, as the method requires.

| Model | CV MAE mean (s) | CV MAE sd (s) | Test MAE (s) | Test RMSE (s) | Test R² |
|---|---|---|---|---|---|
| A* only | – | – | 4.05 | 7.03 | 0.9856 |
| Linear regression | 3.14 | 0.27 | 2.84 | 4.04 | 0.9953 |
| Random forest | 3.14 | 0.44 | 2.78 | 4.35 | 0.9945 |
| Gradient boosting (chosen by CV) | 3.10 | 0.42 | 2.95 | 4.42 | 0.9943 |

The three learned models are within about 0.2 s of each other, and the spread between folds (sd 0.3–0.4 s) is
of the same size. So the data does not clearly separate them. A* is already close because the fake engine
computes A* on the same road graph it drives on, which flatters A*. These numbers are not evidence about
real-world ETA accuracy.

## Linear-algebra check

`linear_math.py` solves the normal equation and runs gradient descent on the same data, then compares
both with sklearn. On the training data the largest coefficient difference was 8.9e-12 (normal
equation) and 1.0e-6 (gradient descent, standardised features). The unit tests cover this too.

## Hotspots

`app/ml/hotspots.py` uses completed incidents only, each counted once (the same incident appears under both
strategies), giving 1102 incidents across the three blocks. K-Means on metre-projected coordinates, with k
chosen from the inertia elbow, gave k = 4. DBSCAN (haversine, eps 300 m, min_samples 5) found 1 cluster and
0 noise points, so on this synthetic layout the density clustering is not very informative. Output:
`backend/data/hotspots.geojson`, coordinates as [lon, lat].

## Not done

- No plots of residuals or learning curves are produced yet.
- No comparison on real trip data (none exists in this project).
