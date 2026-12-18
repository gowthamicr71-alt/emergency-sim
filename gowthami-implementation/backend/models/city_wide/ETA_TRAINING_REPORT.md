# City-wide ETA training: reconciliation and results

Data: `backend/data/city_wide/trips.csv` and `runs.csv` (Ryan's unmodified SimulationEngine, OSM road graph).
Not used: `backend/data/real_engine/trips.csv`. Outputs are written to this folder only; the earlier
`backend/models/eta.joblib`, `model_comparison.csv` and `eta_metrics.json` were not overwritten.

## 1. Run reconciliation (32 runs = 8 seeds x 2 strategies x 2 rates)

| Quantity | Total | Source |
|---|---|---|
| Incidents reported | 3,838 | runs.csv `reported` |
| Dispatched | 3,358 | runs.csv `dispatched` |
| Arrived (completed) | 3,286 | runs.csv `arrived` = trips.csv rows (3,286) |
| Reported but never dispatched | 480 | reported - dispatched |
| Dispatched but not arrived by run end (horizon-censored) | 72 | dispatched - arrived |
| Unanswered (all not arrived) | 552 | runs.csv `unanswered` = 480 + 72 |

- 6 incidents/h runs (16 runs): all drained; zero open dispatches.
- 25 incidents/h runs (16 runs): not drained (`drained = False`). The 72 horizon-censored dispatches
  all come from these runs (naive 41, smart 31). They are kept in the run totals and are not in trips.csv.
- The 480 never-dispatched incidents are kept in the run totals. The data does not record why each one was
  not dispatched, so their cause is not reported here.

## 2. From trips to training rows

| Group | Rows |
|---|---|
| trips.csv rows | 3,286 |
| Excluded: naive-strategy trips with blank `astar_eta_s` and every feature column (`route_km`, `n_junctions`, `hour`, `is_weekend`, `mean_congestion`, `n_signals`) | 1,638 (naive 25/h: 1,253; naive 6/h: 385) |
| Usable (smart-strategy trips, both rates) | 1,648 |

The exclusion is structural. The naive strategy does not record the A* estimate or the feature columns, so no
residual target `actual - astar` can be built for those rows. Training therefore covers smart-dispatch trips only.
The reason the engine leaves those columns blank for naive trips has not been checked in the engine code.

Split: 80/20 grouped by seed (GroupShuffleSplit, random_state 1): 1,240 train, 408 test. Model choice by
5-fold GroupKFold on the training seeds only. Final model refit on all 1,648 trips.

## 3. Results (test set, 408 trips)

| Model | Test MAE (s) | Test RMSE (s) | Test R2 |
|---|---|---|---|
| A* estimate alone (`astar_eta_s`) | 320.8 | 366.4 | 0.353 |
| Engine estimate (`baseline_eta_s`) | **15.6** | 84.2 | 0.966 |
| Linear regression (on A* residual) | 35.1 | **82.8** | **0.967** |
| Random forest (on A* residual) | 25.6 | 84.4 | 0.966 |
| Gradient boosting (on A* residual) | 27.1 | 85.7 | 0.965 |

Grouped CV MAE (training seeds): linear 39.8 s (sd 4.5), random forest 30.8 s (sd 4.1), gradient boosting 34.5 s (sd 6.7).
Chosen model: random forest (lowest CV MAE).

Linear-algebra check against scikit-learn: max abs difference 3.1e-11 (normal equation), 4.5e-12 (gradient descent).

## 4. What this means

- The learned models correct the A* estimate substantially (MAE 320.8 s down to 25.6 s).
- They do **not** beat the engine's own estimate on MAE: 15.6 s vs 25.6 s for the chosen random forest.
  The learned models are close on RMSE and R2. The ETA model is therefore not a clear improvement over the
  engine's estimate on this data.
- The test set has 408 trips from a small number of seeds, so these figures have wide uncertainty. Seed-level
  variation is shown only by the CV sd values.
- Only smart-dispatch trips are modelled. Results do not apply to naive dispatch.
- Results describe Ryan's simulated OSM map and the simulated incident mix. They are not measured response times.

## 5. Files

- `eta.joblib`: chosen model (random forest) refit on all 1,648 smart trips.
- `model_comparison.csv`, `eta_metrics.json`: metrics above.
