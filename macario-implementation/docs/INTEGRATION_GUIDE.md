# Integration guide (for the final merge — do not do this yet)

This folder is self-contained. Integration is a separate, later task done in the team repository.

## 1. Copy Macario's files into the repo layout from the team guide

| From `macario-implementation/` | To `emergency-sim/` |
|---|---|
| `backend/app/sim/entities.py`, `traffic.py`, `snapshot.py` | `backend/app/sim/` |
| `backend/app/adapters/` | `backend/app/adapters/` |
| `backend/app/config.py`, `main.py` | `backend/app/` |
| `backend/app/fake_engine.py` | `backend/app/` (keep it: tests and offline demos use it) |
| `backend/tests/*` | `backend/tests/` |
| `frontend/` (without `node_modules/`, `dist/`) | `frontend/` |
| `data/stations.csv` | only if Gowthami's `load_fleet` has no stations file yet; otherwise keep hers |
| `docs/`, `gis/`, `tools/`, `scripts/` | same names |

Check for name clashes first: if Ryan's branch already has `entities.py` or `traffic.py`, diff them and
keep one version (these two files are Macario's per the guide).

## 2. Switch the server to the real engine

```powershell
$env:ENGINE = "app.sim.engine:build_engine"
```
```powershell
$env:RESULTS_SOURCE = "app.db.crud:kpis_by_strategy"
```
```powershell
uvicorn app.main:app --app-dir backend
```

`check_engine` refuses to start if Ryan's engine misses a method, and names what is missing.

To turn on the database and ML when they're ready, change the defaults in
`engine_adapter.build_engine` (`db=False, use_ml=False`). Better still, add `DB` and `USE_ML`
settings. That is a small, reviewed change at integration time.

## 3. Run the contract tests against Ryan's engine

`tests/test_snapshot_contract.py` builds the FakeEngine. Add one parametrised case that builds
Ryan's engine with `db=False` and runs the same checks: snapshot validation through a run, `[lat, lon]`
ranges, and trip-log fields. This test is how both sides agree on the snapshot shape.

## 4. Things to agree with the team (open questions)

1. `POST /control {"action": "strategy"}`: accept the proposal or drop the dropdown.
2. Incident type list: the dashboard dropdown must match Ryan's/Gowthami's types.
3. Does `add_incident` raise `ValueError` for off-map points? The API maps `ValueError` to 422.
4. `stations.csv`: the illustrative file here, or Gowthami's real one. The columns are the same.
5. Pass `db=` / `use_ml=` through settings, or keep them off for the live demo?

## 5. After merging

* `pytest` from the repo root (the `pythonpath` setting is in `pyproject.toml`).
* `npm ci && npm run build` in `frontend/`.
* Follow [DEMO_CHECKLIST.md](DEMO_CHECKLIST.md).
