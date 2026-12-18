# Gowthami's part: database, incidents, ML and analytics

Emergency dispatch simulator, data side. Owns the PostgreSQL schema and CRUD, the Poisson incident
generator, fleet loading, the ETA correction model, hotspots, the headless experiment runner and the KPI
statistics.

**Everything here runs on synthetic data from a development stand-in engine (`app/fake_engine.py`).**
It is not Ryan's engine and not real road or emergency data. Results describe the simulator.

## Setup (Windows PowerShell, Python 3.12)

```powershell
cd backend
py -3.12 -m venv ..\.venv
..\.venv\Scripts\python -m pip install -r requirements.txt
```
Optional, for the destructive database tests on a throwaway local PostgreSQL:
```powershell
..\.venv\Scripts\python -m pip install -r requirements-dev.txt
```

Copy `backend/.env.example` to `backend/.env` and fill in your own database user and password. Never commit `.env`.

## Run the tests

```powershell
cd backend
..\.venv\Scripts\python -m pytest
```
Database tests are skipped unless `TEST_DATABASE_URL` is set. When set, it **must** name a database whose name
ends in `_test` (for example `emergency_sim_test`). The tests drop and recreate the schema in that database.
They refuse to run against `emergency_sim`.

## Regenerate the data and models

```powershell
cd backend
..\.venv\Scripts\python scripts\run_headless.py dataset --seeds 30 --horizon-s 7200     # data\trips.csv, runs.csv, incidents.csv
..\.venv\Scripts\python scripts\run_headless.py compare --seeds 30 --horizon-s 7200 --rate 6
..\.venv\Scripts\python scripts\run_headless.py compare --seeds 30 --horizon-s 7200 --rate 25
..\.venv\Scripts\python -m app.ml.train_eta                                             # models\eta.joblib
..\.venv\Scripts\python -m app.ml.hotspots                                              # data\hotspots.geojson
..\.venv\Scripts\python scripts\validate_incidents.py                                   # data\incident_validation.json
..\.venv\Scripts\python scripts\make_er_diagram.py                                      # ..\docs\er_diagram.svg
..\.venv\Scripts\python scripts\make_schema_sql.py                                      # app\db\schema.sql (generated)
```

## Layout

```
backend/app/db/            schema.sql (generated, do not hand-edit), models.py (copy of Ryan's), crud.py, seed.py, session.py
backend/app/sim/           incidents.py (Poisson generator), fleet.py (stations.csv -> units)
backend/app/sim/entities.py, traffic.py, fake_engine.py   MARKED COPIES of Macario's files (see below)
backend/app/analytics/     kpis.py: KPI formulas and statistics (no database access)
backend/app/ml/            linear_math.py, predict.py, train_eta.py, hotspots.py
backend/scripts/           run_headless.py, validate_incidents.py, make_er_diagram.py, make_schema_sql.py
backend/tests/             unit tests (no DB) and database tests (need TEST_DATABASE_URL)
backend/data/              trips.csv, runs.csv, incidents.csv, comparison summaries, hotspots, KS results
backend/models/            eta.joblib (trained model), eta_metrics.json, model_comparison.csv
docs/                      design, ML, KPI, experiment and showcase documents, ER diagram
notebooks/                 eda_and_training.ipynb (not executed yet)
```

## Important limits

- **Schema follows Ryan's `db/models.py` (team decision, 2026-12-05).** The tables, codes and constraints are
  his; `models.py` is a marked copy and `schema.sql` is generated from it (`scripts/make_schema_sql.py`).
  Consequences: Ryan's `sim_run` has no load (rate) or purpose column, so the DB can no longer separate runs
  by arrival rate; the load comparison (6 vs 25 per hour) lives in the CSV outputs. `traffic_snapshot`, the
  per-type service times and the probability columns are gone.
- **Marked copies.** `entities.py`, `traffic.py`, `fake_engine.py` and `data/stations.csv` are copies of
  Macario's files. Each copy carries a banner. Changes must be made by Macario and copied here, not edited here.
- **Ryan's engine is partly tested.** `backend/app/integration/ryan_adapter.py` plugs the ETA model and a trip
  recorder into Ryan's real `SimulationEngine` (his `core/` and `sim/`, on a synthetic grid). Run the tests with
  `RYAN_REPO` set to his folder. His database layer and real road map were not run. See `docs/INTEGRATION_NOTES.md`.
- **Headless runs do not write to PostgreSQL.** The runner writes CSV files only.
- **Travel-only utilisation.** The runner reports drive time to the scene, which is lower than the documented
  definition in `docs/KPI_DEFINITIONS.md`. Scene time is not recorded in the trip log.
- **Canonical engine (2026-12-16).** The team's canonical Ryan engine is `ryan-engine-head` (commit `980e6d6`).
  `app/integration/` now also works with it: head lacks `incident_node`, `returned_home`, `traffic_rng` and
  `engine.report`, so small shims fill these from the engine's own snapshots and generator, and fall back to the
  newer API when it is present. The DB and integration suite passed on both: `68 passed` against head and against the
  archive engine, on a throwaway `_test` database. The stored `data/city_wide` and `data/real_engine` CSVs have
  `returned_home` and `incident_node`, so they were generated with the **archive** engine, not head.
- **Full-cycle utilisation (dispatch to return home).** `scripts/utilisation_full_cycle.py` measures it from Ryan's
  per-tick snapshots without changing his code. On head (rate 6/h, 2 h, 3 seeds) it gives 0.16–0.24, against a
  lower bound of 0.10–0.16 from the trip records; the drive home is 23–35 % of busy time
  (`data/city_wide/utilisation_full_cycle.json`).
- **Map cache for real-engine runs (not packaged).** `scripts/run_real_engine.py`, `scripts/utilisation_full_cycle.py`
  and the real-engine tests read Ryan's city graph from `MAP_CACHE`, default `../maps-cache/city` (`cache/graph.graphml`,
  about 238 MB). If the file is missing, `run_real_engine.py` lets Ryan's loader download it from OpenStreetMap
  (Overpass API, via `osmnx==2.1.2`, now in `requirements.txt`). `utilisation_full_cycle.py` refuses to start, and the
  tests skip instead of downloading. Map data © OpenStreetMap contributors, under the Open
  Database License (ODbL) 1.0 (https://www.openstreetmap.org/copyright). Keep that attribution on any output derived
  from it.
- **Matrix rerun on the canonical engine (2026-12-18).** The 32-run matrix (8 seeds × rates 6 and 25 × naive and smart,
  8 h) was rerun on `ryan-engine-head` into `data/city_wide_head/`. Its `runs.csv` and `trips.csv` are identical to
  `data/city_wide/` (32 of 32 runs, 3,286 of 3,286 trips), so the archive and head engines give the same results
  here. KPIs: `data/city_wide_head/kpis.json`. ETA model: `models/city_wide_head/`.
- **Main database `emergency_sim` (2026-12-18).** The schema and seed were applied additively, and all 32 runs were
  persisted with `scripts/persist_experiments.py`. Reconciled: rate 6 matches the CSVs exactly. Rate 25 matches when
  the database is cut at the CSV end time (14 h). After that, persistence keeps answering queued incidents until
  every dispatch completes. Totals: 32 runs, 3,838 incidents, 3,826 dispatches.
- **Seed junctions fixed (2026-12-18).** `python -m app.db.seed` now snaps stations to Ryan's city graph (needs
  `RYAN_REPO` and the map cache); `--grid` keeps the development grid for tests only. The 9 stations and 18 units in
  `emergency_sim` had grid junction ids (30–157). With the owner's approval they were moved to city junctions; the
  before and after ids are in `docs/STATION_NODES_FIX_2026-12-18.json`.
- **Synthetic results.** The ETA model, hotspots and the strategy comparison are all on synthetic data. The
  25-per-hour comparison shows no significant difference between naive and smart dispatch.
