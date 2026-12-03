# Gowthami's part: database, incidents and ML

This folder has every file in Gowthami's guide, written out and tested. Copy it into the
team repo, keep the files marked as hers, and follow the steps below in order.

## What is in here

| Folder / file | Whose | What it is |
| --- | --- | --- |
| `backend/app/db/schema.sql` | **Gowthami** | 8 tables, CHECK constraints, view, trigger, indexes |
| `backend/app/db/session.py`, `models.py`, `crud.py`, `seed.py` | **Gowthami** | Connection, table classes, every DB function the engine calls, seed data |
| `backend/app/sim/incidents.py`, `fleet.py` | **Gowthami** | Poisson incident generator, service times, stations.csv → stations + units |
| `backend/app/ml/predict.py`, `train_eta.py`, `hotspots.py` | **Gowthami** | ETA model (A* + learned correction), training script, K-Means/DBSCAN hotspots |
| `backend/scripts/run_headless.py` | **Gowthami** | Runs the engine without the website: ML dataset + naive-vs-smart experiments |
| `backend/tests/test_db.py`, `test_crud.py`, `test_incidents.py` | **Gowthami** | 10 tests: trigger, view, constraints, every CRUD function, Poisson generator |
| `notebooks/01_poisson_validation.ipynb` | **Gowthami** | Week 5 statistics: counts, exponential gaps, KS and chi-square tests |
| `notebooks/02_eda_and_training.ipynb` | **Gowthami** | Week 8: EDA, 3 models + baselines, plots, normal equation, gradient descent |
| `docs/er_diagram.png` / `.svg` / `.dbml` | **Gowthami** | ER diagram (PNG for the report, DBML to edit at dbdiagram.io) |
| `docs/make_er_diagram.py` | **Gowthami** | Re-draws the PNG if the schema changes (needs Graphviz) |
| `docs/normalisation.md` | **Gowthami** | 3NF check per table + the deliberate `dispatch.run_id` exception |
| `docs/showcase_queries.sql`, `kpi_queries.sql` | **Gowthami** | Week 6 showcase queries, week 9 KPI and utilisation queries |
| `backend/app/config.py`, `app/graph/*`, `requirements.txt` | Ryan | **Copies** from Ryan's guide so this code runs. Use his versions once he pushes them. |
| `backend/app/sim/entities.py` | Macario | **Copy** from Macario's guide. Use his version once he pushes it. |
| `data/stations_sample.csv` | placeholder | Made-up stations inside the Jayanagar area, until Macario sends the real `stations.csv` |
| `data/sample_trips_SYNTHETIC.csv` | placeholder | 3,435 trips from a made-up street grid, so the ML notebook can be built now. **Never put its numbers in the report.** |

`test_crud.py` and the two notebooks are additions beyond the guide. `test_crud.py` lets
you test every CRUD function before Ryan's engine exists.

## What was tested, and what wasn't

Tested on PostgreSQL 16 with a fresh database, following the steps below in order:

- `schema.sql`, `seed.py` (9 stations, 18 units), all 10 tests (run twice; they leave no rows behind)
- Both notebooks run top to bottom
- `run_headless.py` in both modes, `train_eta.py`, `hotspots.py`, and both SQL files, with
  Ryan's and Macario's engine code from their guides writing to the database

**Not tested:** downloading the real Bengaluru map (Ryan's `load_graph()` calls
OpenStreetMap, which was blocked where this was tested). Everything ran on a made-up 30 × 30
street grid saved in the same file format. Your numbers on the real map will differ.

## Set up (once)

1. Install **PostgreSQL 16** (includes pgAdmin 4) and **Python 3.12**.
2. In pgAdmin's Query Tool, connected as `postgres`:
   ```sql
   CREATE USER sim WITH PASSWORD 'sim';
   CREATE DATABASE emergency_sim OWNER sim;
   ```
3. Python environment, from the `backend/` folder:
   ```
   python -m venv .venv
   .venv\Scripts\activate            (Windows)
   source .venv/bin/activate         (macOS / Linux)
   pip install -r requirements.txt
   ```
   Every command below is run from `backend/` with the environment active.

## Run it, week by week

| Week | Command | Done when |
| --- | --- | --- |
| 2 | pgAdmin → `emergency_sim` → Query Tool → open `app/db/schema.sql` → Execute (F5). Or `psql -U sim -d emergency_sim -f app/db/schema.sql` | 8 tables + `v_open_incidents` under Schemas → public |
| 2 | Run the three test INSERTs from the guide (step 2.3) and screenshot the errors | UNIQUE and CHECK errors shown |
| 3 | `python -c "from app.db import crud; print(crud.create_run('smart', {'seed': 1}))"` | Prints a run_id; row visible in `sim_run` |
| 4 | Until Macario sends `stations.csv`: copy `data/stations_sample.csv` to `data/stations.csv` | File exists |
| 4 | `python -m app.db.seed` (the first run downloads the map; needs internet) | `seeded 9 stations and 18 units` |
| 4 | pgAdmin → right-click `emergency_sim` → **ERD For Database**; compare with `docs/er_diagram.png` | Same 8 tables and links |
| 4 | `pytest tests/test_db.py tests/test_crud.py` | 6 passed |
| 5 | `pytest tests/test_incidents.py` | 4 passed |
| 5 | `jupyter notebook ../notebooks` → open `01_poisson_validation` → Run All | mean ≈ variance ≈ 6; KS p > 0.05 |
| 6 | Once the simulator runs in the browser: open `docs/showcase_queries.sql` in pgAdmin and run each query | 7 results; screenshot each |
| 7 | When Ryan's engine is merged: `python -m scripts.run_headless --mode dataset --hours 12 --rate 18 --seeds 1 2 3 4 5` | `data/trips.csv` with a few thousand trips |
| 8 | Open `02_eda_and_training` → Run All (it now uses your real `trips.csv`) | Metrics table + 6 charts; it prints the best model |
| 8 | Set that model in `app/ml/train_eta.py` (one line), then `python -m app.ml.train_eta` | `app/ml/models/eta.joblib` saved → tell Ryan (handoff 6) |
| 8 | After some runs are in the database: `python -m app.ml.hotspots` | `data/hotspots.geojson` + `data/elbow.png` → send to Macario |
| 9 | Clear old runs: `TRUNCATE sim_run CASCADE;` in pgAdmin, then `python -m scripts.run_headless --mode compare --hours 4 --seeds 1 2 3 4 5` | One KPI row per strategy |
| 9 | Repeat with `--rate 25` (clear runs first) and run `docs/kpi_queries.sql` | Results for normal and busy load |

## Things to know

- **Committing:** commit only the files marked **Gowthami** above. Don't commit the copies of
  Ryan's and Macario's files, `stations_sample.csv` once the real one exists, or
  `sample_trips_SYNTHETIC.csv` if the team wants a clean repo. Never commit `.venv/`.
- **The sample trips are fake.** The notebook warns you when it falls back to them. Re-run it
  on `data/trips.csv` before you copy any number into the report.
- **Low load means equal results.** At 6 incidents per hour naive and smart dispatch often
  give the same numbers, because units are rarely all busy. That's why week 9 also runs a busy
  day (`--rate 25`).
- **Hotspots need enough incidents.** With only a few dozen incidents in the database DBSCAN
  finds 1 cluster or none. Run hotspots after the week-9 experiments.
- **The viva is yours.** Read every file and its docstrings, and run each step yourself, so
  you can explain any line: the guide's viva table lists the likely questions.
