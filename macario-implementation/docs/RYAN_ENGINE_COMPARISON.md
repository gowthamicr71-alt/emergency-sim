# Ryan engine: which copy should be canonical

Status: **decided 2026-12-15 by the project owner: the canonical engine is `ryan-engine-head`**, the read-only export of the desktop repo at commit `980e6d6`. The packaged copy `C:\dispatch\ryan-engine` is SHA-256 identical to it (81 files; it adds only `SOURCE.txt`). No Ryan file was modified. Nothing was committed, pushed, or changed on GitHub.

## 1. The three copies

| Label | Location | What it is |
|---|---|---|
| **archive** | `C:\Users\MACARIO ANDRIC\Downloads\emergency-sim-main.zip` (171 members), extracted to a scratch folder for reading | Ryan's original delivered project |
| **scratch** | `…\scratchpad\ryan\emergency-sim-main` (used as `RYAN_REPO` for every integration run so far) | A copy of the archive |
| **desktop** | `C:\Users\MACARIO ANDRIC\Desktop\traffic-simulator_capstone`, git HEAD `980e6d6` (2026-12-03), working tree clean | A git repository (`merge: add the emergency dispatch simulator backend (M0-M6)`) |

## 2. File-level comparison (SHA-256 of every file)

- **archive vs scratch:** identical. All 105 root-level files match, and the nested `emergency-sim/`
  folder (36 files) matches too. The scratch copy is a byte-exact copy of the archive.
- **archive vs desktop (git-tracked files):** 55 files are present in both with identical content in
  29 cases and different content in 26 (`sim/engine.py`, `sim/traffic.py`, `core/manager.py`,
  `core/scheduling.py`, `sim/fleet.py`, `sim/clock.py`, `scripts/run_headless.py`, `server/auth.py`,
  `db/repository.py`, `tests/unit/*`, docs, `pyproject.toml`, and others). 60 archive files are absent
  from desktop, including the whole nested `emergency-sim/` folder and 24 top-level files
  (`server/` routes, `scripts/load_test.py`, `scripts/race_test.py`, `server/config.py`, …).
- The desktop working tree has no uncommitted changes.

## 3. Method-level differences (archive minus desktop HEAD)

| File | Methods only in archive | Methods only in desktop HEAD |
|---|---|---|
| `sim/engine.py` | `dispatch_incident`, `report`, `returned_home`, `_record_assignment`, `_tick_locked` | none |
| `sim/traffic.py` | `traffic_rng` | none |
| `core/manager.py` | `dispatch_incident`, `_dispatch` | none |
| `core/scheduling.py` | `remove` | none |
| `sim/fleet.py` | `fleet_from_records` | none |
| `sim/clock.py` | `real_tick_s`, `set_real_tick` | `set_speed`, `speed` |

`core/strategies.py` and `sim/routing.py` are identical in both.

## 4. What our code actually calls (grep of both integration backends)

| Ryan symbol | Used by our code | Where it exists |
|---|---|---|
| `traffic_rng` | **yes**: `macario …/adapters/ryan_engine.py`, `gowthami …/integration/ryan_runner.py`, Macario's ALT validation | **archive / scratch only** (desktop defines it in `scripts/run_headless.py`, not in `sim/traffic.py`) |
| `returned_home` (recorder callback) | **yes**: `gowthami …/integration/db_sync.py`, `ryan_adapter.py`, `ryan_runner.py`, `run_real_engine.py` | archive and desktop |
| `dispatch_incident` | no | archive only |
| `set_speed` / `speed` | no. Only our own `fake_engine.py` has them. | desktop only |
| `real_tick_s` / `set_real_tick` | no | archive only |

## 5. Evidence that the archive is the version our work depends on

- All integration runs so far (the persisted experiments in the database, the ETA trips, the ALT
  validation, and the Macario backend with `ENGINE=ryan`) used the scratch copy, which is byte-identical
  to the archive. The desktop copy cannot run our code as it stands: `traffic_rng` is missing from
  `sim/traffic.py`, so `ryan_runner.py` fails with an `AttributeError` (this happened on the first
  persistence attempt, log `persist_horizon_run.log`).
- The archive is the file the project received as Ryan's contribution (`Downloads\emergency-sim-main.zip`),
  and the integration plan names it as the full project.
- The desktop HEAD is a git snapshot that contains a *different* clock and a different
  `run_headless` random stream. It is the only copy that has `set_speed`, which our code does not use.

## 6. The nested copy of Gowthami's backend inside the archive

`emergency-sim/backend/` (36 files) is an **older** snapshot of Gowthami's part. Compared with the current
`gowthami-implementation/backend`, 20 of its Python files differ and 9 files exist only in the nested
copy (for example `app/graph/loader.py`, `app/graph/road_graph.py`). Gowthami's current code (commit
`9789c9c`, plus later uncommitted changes) is the one all tests and results were produced from. The
nested copy must not be copied into the integration.

## 7. Recommendation

1. **Canonical Ryan engine: the archive** (`Downloads\emergency-sim-main.zip`, equal to the scratch copy).
   It is the delivered contribution, it contains every symbol our code calls, and all results so far
   came from it.
2. **Keep the desktop repository as a reference snapshot**, unchanged. Its clock and `run_headless`
   differences should be reported to Ryan before anything is merged from it.
3. **Do not use the nested `emergency-sim/backend`** as Gowthami's code. It is out of date.
4. **Before the final package:** pin the archive's SHA-256 in `provenance.json` so the canonical copy is
   checkable, and record that the desktop repository was not used.

Ryan's original files were not modified in any of this. Both copies remain in place.
