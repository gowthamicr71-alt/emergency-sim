# Viva preparation (Gowthami)

Questions an examiner may ask, with the answer grounded in this repository. Check each answer against the
code before the viva; the numbers come from `backend/data` and `backend/models`.

## Database

**Why is `schema.sql` generated, and not `create_all()`?**
`create_all()` cannot create the trigger, the view or the partial index. So `scripts/make_schema_sql.py` builds
`schema.sql` from Ryan's models, the reference rows and `sql/postgres_objects.sql`, and the file is never edited
by hand. `tests/test_db.py::test_orm_matches_the_database` checks that every ORM column exists in the database.

**How do you stop a unit being sent to two incidents?**
Two layers, both from Ryan's schema. The partial unique index `uq_dispatch_one_open_per_unit` allows only one open
dispatch per unit, and `unique incident_id` allows only one dispatch per incident. `crud.log_dispatch` turns the
refusal into `DispatchRejected`. The test `test_raw_sql_double_booking_is_refused_by_the_database` bypasses the
application and shows the database refusing it. The trigger `trg_mark_unit_busy` sets the unit EN_ROUTE.

**Is the schema normalised?**
To 3NF; see `docs/normalisation.md`. The schema is Ryan's, so the answer is his too. `incident.lat/lon` and
`node_id` repeat the node position on purpose, so the map and the database need no join to the road graph.

**Why does `dispatch` not have a `run_id`?**
The run follows from the incident: `dispatch.incident_id` gives `incident.run_id`. Keeping a second copy would
need a check to stay consistent, so the schema leaves it out. The KPI queries join through `incident`, and
`idx_incident_run` covers the per-run lookups.

**Why does the seed never delete?**
Experiment data must survive a re-seed. The seed uses `ON CONFLICT DO NOTHING` and raises `SeedMismatch` when a
stations or units in the database disagree with `data/stations.csv`, instead of overwriting them.

**Why do destructive tests refuse non-`_test` databases?**
`destructive_test_url()` checks the name. It is a guard against running `DROP SCHEMA` on the real database by mistake.

## Incidents

**Why a Poisson process?**
Emergencies arrive independently at a roughly steady rate. Gaps between arrivals are exponential with mean 3600/rate.
`tests/test_incidents.py` checks the mix and the timing; `scripts/validate_incidents.py` runs a KS test (results in `docs/INCIDENT_MODEL.md`).

**Is the generator validated against real data?**
No. This project has no real emergency data. The KS test checks that the implementation matches the model we wrote, which is a different claim.

## Machine learning

**Why predict the correction and not the ETA?**
A* is already a good baseline. The model learns what A* misses. `predict_eta` falls back to A* if the model is missing or the input is bad.

**Why grouped splits?**
Trips from the same seed share incidents and traffic. A random split would let the model see the same run in training and test, and overstate accuracy. `GroupShuffleSplit` and `GroupKFold` split by seed.

**How did you choose the model?**
By 5-fold grouped CV on the training seeds only. The test set was not used for the choice. Gradient boosting had the lowest CV error, but random forest had the lowest test error. The three learned models are within about 0.2 s of each other, so say that the data does not clearly separate them.

**Your model barely beats A*. Why is that not suspicious?**
It is on purpose, and it is limited. The fake engine computes A* on the same road graph it drives on, so A* is flattered.
The best test MAE is 2.78 s (random forest) against 4.05 s for A*, on synthetic data only. Say this plainly in the viva.

**Why do the linear-algebra checks matter?**
`linear_math.py` solves the normal equation and runs gradient descent, and both agree with scikit-learn to within 1e-11 and 1e-6 on the training data.

**What is the risk of using `joblib`?**
Loading a pickle can run code. Only load `models/eta.joblib` from this repository, and `load_model` refuses a file whose features or target differ from the code.

## Experiments and statistics

**What does "smart" mean here?**
Smart dispatch sorts incidents by severity and sends the unit with the lowest A* travel time. Naive dispatch uses the closest unit by straight-line distance.

**Does smart dispatch work?**
At 6 incidents per hour, yes, but only by about 2 seconds on average (paired p = 6 × 10⁻⁷). At 25 per hour the difference is not significant (p = 0.35). Say both results. Do not claim smart dispatch is better in general.

**Why a paired test?**
Each seed produces the same incident stream under both strategies. The paired test removes the between-seed variation, which is larger than the strategy effect.

**What is travel-only utilisation and why not the documented definition?**
The documented definition counts scene time too. The trip log does not record completion times, so the runner reports drive time only. It is a lower bound. Say this if asked.

**What do the 95 % intervals mean?**
A t-interval over the 30 seeds. It estimates the mean of the simulator's outcome, not the range of individual runs.

## Honest limits to state

- All results are from a development stand-in engine, not the real road network.
- The schema follows Ryan's `db/models.py` (team decision, 2026-12-05). `sim_run` has no load column, so the
  6-versus-25-per-hour split exists only in the CSV outputs.
- Ryan's engine was run only on a synthetic grid, with his core and sim code and our adapters. His database layer
  and real map were not run, and the model's features (no signals, weekday guess) differ from his graph.
- The headless runner does not log to PostgreSQL.
