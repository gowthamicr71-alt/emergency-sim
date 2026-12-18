# Testing

## How to run
```powershell
.venv\Scripts\python -m pytest
```
```powershell
cd frontend; npm run build
```
The tests need no database, no network and no teammate code. They use the FakeEngine and a small
synthetic graph, and they are deterministic (all randomness is seeded).

> **Latest results:** [TEST_RESULTS_2026-12-15.md](TEST_RESULTS_2026-12-15.md). On 2026-12-15 the full backend run without `RYAN_REPO` gave `113 passed, 24 skipped`; with `RYAN_REPO`, the Ryan-gated and ALT tests gave `25 passed`. The table below is the 2026-12-04 record, kept for history.

## Results — recorded 2026-12-04, Windows 11, Python 3.12.10, packages as in requirements.txt

| File | Tests | Result |
|---|---:|---|
| `test_entities.py` | 22 | passed |
| `test_traffic.py` | 23 | passed |
| `test_snapshot_contract.py` | 17 | passed |
| `test_api.py` | 36 | passed |
| `test_fake_engine.py` | 10 | passed |
| **Total** | **108** | **108 passed** (about 5–25 s) |

`test_api.py` and `test_fake_engine.py` were re-run three times in a row, with 46/46 passing each
time. One warning appears: Starlette's `TestClient` says `httpx` support is deprecated. It comes
from the installed library, not from this code.

Frontend: `npm run build` (Vite 5.4.21) succeeded and produced `dist/` (JS about 696 kB, 203 kB
gzipped). There are no automated frontend tests.

## What is covered

| Requirement | Tests |
|---|---|
| Vehicle lifecycle; illegal transitions raise and leave state unchanged | `test_entities.py::test_full_lifecycle`, `test_idle_unit_cannot_*`, `test_bad_routes_are_rejected_and_state_is_unchanged` |
| Subclass speed factors 0.75 / 0.80 / 0.70; factory; abstract base | `test_subclass_types_and_speed_factors`, `test_factory_*`, `test_vehicle_is_abstract` |
| Incident/Station validation | `test_incident_defaults_and_validation`, `test_station_validation_and_unit_type` |
| Congestion ≥ 1, peaks at 09:00 and 18:30, weekend at half strength | `test_traffic.py::test_rush_peaks_at_0900_and_1830`, `test_congestion_is_always_at_least_one`, `test_weekend_is_half_strength` |
| Seeded, no global random state | `test_same_seed_same_traffic_and_no_global_random` |
| Jams: validation, > 20 % change reporting, expiry | `test_jam_reported_as_changed_then_expires`, `test_small_change_is_not_reported`, `test_add_jam_validation` |
| Signal FSM 30/30/5 s, offsets, override holds GREEN, cycling resumes | `test_signal_cycle_timings`, `test_signal_offset_and_large_step`, `test_override_holds_green_and_release_resumes_cycle`, `test_signal_penalty_and_preempt` |
| Green corridor within 300 m | `test_corridor_covers_only_signals_within_300m_ahead`, `test_fake_engine.py::test_green_corridor_only_for_smart` |
| Snapshot contract through a whole run; `[lat, lon]` order; GeoJSON `[lon, lat]` | `test_snapshot_contract.py` |
| Engine contract check | `test_fake_engine_meets_engine_contract`, `test_api.py::test_custom_engine_factory_is_checked` |
| Every endpoint, validation (422), 201 codes, CORS | `test_api.py` |
| WebSocket: first snapshot, live ticks, two clients, cleanup, slow or dead clients dropped | `test_websocket_sends_snapshot`, `test_live_loop_streams_ticks`, `test_two_websocket_clients_and_cleanup`, `test_broadcast_drops_dead_and_slow_clients` |
| Strategy switch rebuilds the engine and keeps the speed | `test_strategy_switch_rebuilds_engine` |
| `/results` source configured, or failing gracefully | `test_results_from_a_configured_source`, `test_results_source_failure_returns_empty` |
| Smart re-routes around a new jam; severity-first vs FIFO | `test_fake_engine.py` |

## Manual check (done 2026-12-04 in a browser)
API (uvicorn) and the built dashboard served together:
* The header showed "● Connected"; the clock advanced; stations, units, signals and congestion were
  drawn.
* Clicking the map in "incident" mode reported an incident (toast shown); units busy rose from 2 to
  3 and a route line appeared.
* The Results tab showed the empty-state message (no results source configured).
* Bugs found and fixed in this check: station names were shown as permanent labels (now hover
  only), and unit colours were lost because the canvas renderer can't read CSS variables (now
  plain hex).

## Not tested here (be honest in the report)
* `tools/LoadTester.java` has **not been compiled or run**: there was no `javac` on the development
  machine.
* `docker-compose.yml` and the Dockerfiles have **not been built**: Docker was not installed.
* Integration with Ryan's engine and Gowthami's database: not possible yet (see
  INTEGRATION_GUIDE.md).
* The strategy dropdown, the jam click and pause/resume were only checked through the API tests,
  not by clicking in the browser.
