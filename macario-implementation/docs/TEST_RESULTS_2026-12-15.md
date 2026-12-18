# Test results, 2026-12-15 (local runs on `C:\dispatch`, not pushed)

Every number below is copied from a saved run log. Each row names the copy of the code it ran against. Labels: Implemented, Unit-tested, Integration-tested, DB-verified, Browser-verified, E2E-verified.

## Update 2026-12-16 (read this first; it supersedes older lines marked "superseded")

Every line below comes from a saved log or a check run on 2026-12-16. "Main tree" means `C:\dispatch\CAPSTONE-PROJECT`. "Clean copy" means `C:\dispatch\cleancopy-2026-12-16`: the three rebuilt ZIPs extracted into a new empty folder, with fresh venvs and `npm ci`.

### Test runs

| Suite | Code copy | Exact summary line |
|---|---|---|
| Gowthami backend + DB tests, **canonical engine** (`RYAN_REPO` = `ryan-engine-head`, `TEST_DATABASE_URL` = a database whose name ends in `_test` on the local test cluster `C:\dispatch\pgdata-test`; the URL is not recorded) | main tree, after the head-compatibility edits | `68 passed, 600 warnings in 185.15s (0:03:05)` (00:18:23–00:21:31) |
| Same, with the archive engine (`emergency-sim-main`) | main tree | `68 passed, 600 warnings in 200.73s (0:03:20)` (00:21:31–00:24:53) |
| Macario backend, no `RYAN_REPO` | main tree | `113 passed, 24 skipped, 1 warning in 4.04s` |
| Frontend unit tests | main tree, final code | `Test Files  6 passed (6)` / `Tests  25 passed (25)` (00:43) |
| Frontend build | main tree, final code | `✓ built in 2.49s` |
| Macario backend, no `RYAN_REPO` | clean copy | `113 passed, 24 skipped, 2 warnings in 4.20s` |
| Gowthami backend, no DB, no `RYAN_REPO` | clean copy | `54 passed, 14 skipped in 3.30s` (7 skip on `TEST_DATABASE_URL`, 5 on the missing map cache, 2 on `RYAN_REPO`) |
| Frontend unit tests / build | clean copy | `Tests  25 passed (25)` / `✓ built in 3.08s` |
| Macario backend **with** `RYAN_REPO` = clean-copy `ryan-engine`, no map cache (first run) | clean copy | `2 failed, 135 passed, 2 warnings in 748.37s (0:12:28)` (00:41:34–00:54:07). The 2 failures are `osmnx ResponseStatusCodeError: 'overpass-api.de' responded: 502`. See the unintended download note below |
| Same, rerun offline on the graph that run downloaded (network blocked with a dead proxy) | clean copy | `137 passed, 2 warnings in 518.63s (0:08:38)` (00:56:00–01:04:44) |
| Macario backend, no `RYAN_REPO`, after adding the `needs_map` guard | main tree | `113 passed, 24 skipped, 1 warning in 5.32s` (00:56) |
| `tests/test_ryan_engine.py` with `RYAN_REPO`, cache pointed at an empty folder, network blocked | main tree | `2 passed, 14 skipped in 0.22s`: the 13 city-map tests skip with "no cached city graph … (tests do not download the map)" |
| Ryan-gated + ALT, earlier log | main tree, 2026-12-14 | `25 passed, 1 warning in 785.36s (0:13:05)`. Log: `…\s\294002840878\scratchpad\ryan_alt_after_thread.txt` in the session temp folder, created 2026-12-14 23:12:58, last written 23:26:07 |

The test cluster had 13 empty internal folders missing (`pg_notify`, `pg_wal\archive_status` and others; PostgreSQL does not keep them in some copies). They were created empty so the server would start. It was stopped with `pg_ctl stop -m fast` after the runs. The main `emergency_sim` database was not touched by these tests.

**Engine provenance finding.** The stored `data/city_wide` and `data/real_engine` `runs.csv` / `trips.csv` have `returned_home > 0` and `incident_node` filled. The canonical head engine cannot produce those fields, so these files came from the **archive** engine. Their `provenance.json` does not say so. They were not regenerated.

**Unintended download (2026-12-16, 00:41–00:47).** Macario's Ryan-gated tests built the engine on the city
graph. In the clean copy that graph was absent (it is not packaged), so Ryan's unmodified loader fetched it from
OpenStreetMap's Overpass API (`overpass-api.de`). This was a network call outside the approved scope (read-only page
reads and Nominatim). Only the map bounding-box queries were sent; no project or personal data. The first attempt got
a 502 (the 2 failures). A later test succeeded and wrote `C:\dispatch\cleancopy-2026-12-16\maps-cache\city\cache\graph.graphml`
(238,136,092 bytes, slightly different from the main cache because OSM has changed since 2026-12-14). It also wrote a
38 MB ALT index and 4 osmnx response files in `macario-implementation\backend\cache`. All of these are only in the
clean-copy folder; nothing else was changed. **Fix:** `tests/test_ryan_engine.py` now has a `needs_map` guard like
Gowthami's, so these tests skip instead of downloading (proved offline above).

### Blocked
- **Main database** (read-only checks, persisting and reconciling runs, `/results` with `RESULTS_SOURCE=gowthami`, lifecycle steps 13 and 15). Missing item: a password that works for role `emergency_app`. The saved `DATABASE_URL` gave `password authentication failed for user "emergency_app"` on localhost:5432. Per the brief, database work stopped after this first failure, with no retry.
- **OpenCity licence.** Missing item: a readable licence statement. `https://data.opencity.in/dataset/bengaluru-city-traffic-signal-data` and the CKAN API (`/api/3/action/package_show?id=bengaluru-city-traffic-signal-data`) both returned a Cloudflare verification page (HTTP 403) on 2026-12-16. It was not bypassed. The PDFs stay out of the package.

### Signals (Unit-tested, Browser-verified)
- All 24 geocodes were checked against their source PDFs (`data/processed/traffic_signals/geocode_source_check.json`; one reviewer; PDF text plus distance to the named police station): **10 confirmed, 6 wrong, 8 unclear**.
  - Wrong: N R Square, Mother Theresa, Big Bazaar (Hoodi), Gulabi (K Narayanapura), Mysore Road Ring Road (NICE Road), Shivanahalli (Kengeri).
  - Unclear (not placed): Konanakunte, Anand Rao, Dr TCM Royan Road, Hosakerehalli, Jayanagar 27th Cross, M S Ramaiah, Ullasappa, Wilson Garden.
- **124 PDFs:** 30 parsed_ok, 69 parsed_partial, 21 needs_review, 4 manual_visual. The 47 served timing tables are 42 visual transcriptions from the 21 needs_review PDFs plus 5 from the 4 no-text PDFs. The machine-parsed rows (561 rows from 30 files) are not served, because they are per PDF, each PDF covers two junctions, and the rows are not attributed to either.
- **Location status of the 47 tables:** unresolved 30, ambiguous 9, no geocoding record 2, not queried 2, rejected 2, unclear 1, **accepted (confirmed) 1**.
- **Exactly 1 junction** has both a confirmed location and a timing table: Navrang Theatre Junction (12.999958, 77.5526294). The API reports `on_map: 1`, and one marker shows in the browser.

### Facilities (Browser-verified, 1440×900)
- Separate toggles: Hospitals 1,119, Police 142, Fire 22. Clustered at city zoom.
- The details panel shows category, name, address, source (`data_source · osm_tag · osm_id`) and location.
- None of the 1,283 has an address, because the OSM extract has no address fields. The panel says so. 25 are unnamed.
- The 9 operational stations and 18 units are drawn outside the clusters, with their own icons.

### Construction zones
- `data/construction_provenance.json`: 5 news items without a location, 0 located sites, 0 simulated zones.
- **Effect on routing: none.** Only the manual "Add traffic jam" changes routing (`TrafficModel.add_jam`).

### Utilisation, dispatch to return home (Integration-tested on head, `scripts/utilisation_full_cycle.py`, rate 6/h, 2 h, tick 5 s)
| Seed | Naive lower bound / full cycle | Smart lower bound / full cycle |
|---|---|---|
| 1 | 0.1413 / 0.1844 | 0.1412 / 0.1844 |
| 2 | 0.1042 / 0.1594 | 0.1017 / 0.1560 |
| 3 | 0.1573 / 0.2382 | 0.1569 / 0.2374 |

The drive home is 23–35 % of busy time. Every completed dispatch returned home, and all units were idle at the end. Output: `gowthami-implementation/backend/data/city_wide/utilisation_full_cycle.json`.

### Redesign and accessibility (Browser-verified)
- Reference: rasa.com/mantle (read only; cookie banner answered "Reject all").
  - Warm surfaces, mono uppercase data labels, cream primary pills, hairline panels.
  - Loading state (pulsing dot), empty state and error state (boxed alert), all checked on the Results page.
- Narrow widths after the redesign: no page-level horizontal overflow at 768 or 375 px, and no tab-row overflow (`after-live-768.jpg`, `after-live-375.jpg`). The engine subtitle is hidden at those widths.
- Shortened labels reverted: "Incident type", "Engine default", "Dispatch & routes", and the strategy select is no longer truncated. At ≤1280 px the tabs use a 2×2 grid instead of shorter words.
- Screenshots in `C:\dispatch\redesign-screenshots\gap-closure-2026-12-16\` (not packaged):
  - before and after at 1440, after at 1280 and 1024;
  - the reference;
  - `compare-before-after-reference.jpg` (a small overview; open `compare.html` in the same folder to see the three full-size screenshots side by side);
  - the three states;
  - facilities;
  - signals.
- Accessibility: [ACCESSIBILITY_AUDIT_2026-12-16.md](ACCESSIBILITY_AUDIT_2026-12-16.md).
  - Contrast: 0 failures on every tab, lowest 5.58:1.
  - Fixed: map attribution (3.17:1), keyboard trap on map markers, markers not openable by keyboard, unnamed cluster buttons.
- The header used to say "Ryan's simulation engine" even when the fake engine ran. It now reads the engine from `/health`. Both labels were Browser-verified (ENGINE=ryan in the main tree, ENGINE=fake in the clean copy).

### Clean copy: what a new machine needs
- Installs worked from the packaged `requirements*.txt` and `package-lock.json` (pip exit 0, `npm ci` exit 0). npm 12 skipped esbuild's postinstall script, and Vite and Vitest still ran.
- Two files in the clean copy were replaced after extraction to test the engine-label fix: `frontend/src/App.jsx` and `api.js`, copied from the main tree.
- The app started from the clean copy: API `/health` 200 with `engine: fake`, 18 units, `/signal-timings` `on_map: 1`, frontend served and Connected.
- **Map cache: a download is needed for `ENGINE=ryan` and the real-engine tests.** The city graph (`maps-cache/city/cache/graph.graphml`, about 238 MB) and the ALT index are not in any package. Without them, Ryan's loader downloads from OpenStreetMap on first start. Gowthami's map tests skip rather than download. Macario's Ryan-gated tests did **not** (see the unintended download note); they skip too since the 2026-12-16 fix. `ENGINE=fake` and every other test run offline.
- Not in the packages, by design: the 124 OpenCity PDFs (licence), the map cache (size), `.env` (secrets).
- Missing from `gowthami-implementation/backend/requirements.txt`: `osmnx` and `networkx`, which the real-engine tests import through Ryan's loader. In the clean copy those tests skipped on the missing map before reaching the import. Recorded, not changed.

## Automated suites

| Suite | Command (run in) | Code copy | Exact summary line |
|---|---|---|---|
| Macario backend, full, without `RYAN_REPO` | `python -B -m pytest -p no:cacheprovider -rs tests` (`backend/`) | `C:\dispatch` | `113 passed, 24 skipped, 1 warning in 7.18s` (the 24 skips are the Ryan-gated tests) |
| Ryan-gated + ALT vs Ryan's A* | `pytest tests/test_ryan_engine.py tests/test_alt.py` with `RYAN_REPO` = read-only engine export | `C:\dispatch` (threaded `main.py`) | `25 passed, 1 warning in 785.36s (0:13:05)`. Run on 2026-12-14: the log was created at 23:12:58 and last written at 23:26:07, and `main.py` was last written at 22:41:50, so it used the threaded code. The only `backend/app` file changed since is `signal_timings.py`, which these tests do not import |
| Signal-timing loader | `pytest tests/test_signal_timings.py` | `C:\dispatch` | `3 passed in 0.11s` (also included in the full run above) |
| Gowthami backend, without DB | `pytest --continue-on-collection-errors tests` (`gowthami-implementation/backend/`) | `C:\dispatch` | `54 passed, 7 skipped, 1 error in 6.27s`. The error: `tests/test_db.py` cannot be imported because SQLAlchemy is not installed in this venv. The 7 skips are Ryan-gated (superseded 2026-12-16: `68 passed` with the DB, see above) |
| Frontend unit tests | `npm run test -- --run` (`frontend/`) | `C:\dispatch` | `Test Files  6 passed (6)` / `Tests  25 passed (25)` |
| Frontend production build | `npm run build` (`frontend/`) | `C:\dispatch` (final CSS) | `✓ built in 3.77s`, exit 0 |

**Blocked, with two separate needs** (superseded 2026-12-16: Gowthami's DB tests now pass; the main database is blocked on authentication, see above):

- Gowthami's database tests (`test_db.py`, `test_db_sync_real_engine.py`) need:
  - `TEST_DATABASE_URL`, pointing at a throwaway database whose name ends in `_test`. The tests drop and recreate its schema.
  - SQLAlchemy 2.0 and psycopg2-binary in the Python environment. Macario's venv has neither; installing them is a download not done here.
- The read-only checks of the main database, the persisted lifecycle steps and the Results page need `DATABASE_URL` (and `RESULTS_SOURCE=gowthami`). It is not set.

## ALT routing vs Ryan's A* (city graph, 199,287 nodes, 496,809 edges)

Script `alt_city_bench.py` (scratch): 150 random origin–destination pairs on the real city graph, current `C:\dispatch` code.

- Admissibility and consistency, checked over all nodes and edges for 8 targets: 0 violations; worst h − d = +0.000000 s.
- Cost equivalence: free flow 150/150 routed, max |ALT − A*| = 0.000000000 s. With 3,000 jammed roads: 50/50, max difference 0.
- Fallback: with a deliberately broken index, 10 ALT calls gave 10 fallbacks and 10/10 results equal to A*. An unknown node still raises `RouteNotFoundError`.
- Search time per call:
  - ALT: median 135.5 ms, p90 463.3, p99 920.6, max 1,701.3 ms.
  - A*: median 482.9 ms, p90 1,356.8, p99 1,787.7, max 1,973.4 ms.
  - Median nodes expanded: 4,768 (ALT) vs 54,843 (A*).
- Smart-dispatch burst (8 ambulance searches):
  - ALT: median 0.92 s, max 2.31 s.
  - A*: median 2.61 s, max 13.45 s.
- The 2.2 s stall seen live is one Smart dispatch burst of about 8–9 ALT searches under the engine lock. It is ALT, not one slow search.

## KPIs from `runs.csv` / `trips.csv` (no database)

Computed with Gowthami's `app.analytics.kpis`, completed trips only (`kpis_from_csv.py`, scratch). Recomputed run averages match `runs.csv` exactly (max difference 0.000000).

| Rate | Strategy | Runs drained | Arrived | Unanswered | Avg (min) | P90 (min) | ≤ 8 min | Queue wait (min) | ETA MAE (s) |
|---|---|---|---|---|---|---|---|---|---|
| 6 | naive | 8/8 | 385 | 0 | 15.23 | 24.44 | 17.8 % | 0.56 | 22.4 |
| 6 | smart | 8/8 | 385 | 0 | 15.31 | 24.80 | 17.6 % | 0.60 | 21.7 |
| 25 (overloaded, censored) | naive | 0/8 | 1,253 | 281 | 216.72 | 401.70 | 1.1 % | 200.41 | 29.0 |
| 25 (overloaded, censored) | smart | 0/8 | 1,263 | 271 | 215.11 | 400.28 | 1.2 % | 198.85 | 20.9 |

- Paired smart − naive, rate 6: +0.074 min (95 % CI −0.118 to +0.266), p = 0.392.
- Paired smart − naive, rate 25: −1.609 min (CI −6.018 to +2.801), p = 0.417.
- Neither difference is significant.
- Rate 25 never drains, so its response times are censored at the horizon and must not be read as typical response times.
- Unit utilization is not computed because `trips.csv` has no `completed_at`.

## Hotspots

DBSCAN on the stored incident points: **0 clusters, 193 noise points**. Reported as is.

## Browser checks (built-in browser, dev server on 5173, API on 8000, `C:\dispatch` code)

- **Road network layer** — Browser-verified.
  - Off by default. When on, it shows 256,879 segments across the city.
  - A live route's drawn segments: 122/127 lie exactly on the layer. The other 5 are within 0.6–0.8 m (coordinate rounding).
  - Routing is unchanged.
- **Signal plan junctions** — Browser-verified (superseded 2026-12-16: now 1 junction placed, see above).
  - The panel lists 47 tables, with location, geographic match, source and page, and extraction confidence.
  - 2 junctions are placed on the map (Konanakunte, Navrang).
  - N.R. Square and Mother Theresa show "Geocode rejected (contradicts the PDF)".
  - The rest are unresolved or ambiguous and stay off the map.
  - Current phase is shown as "not simulated".
  - The two rejections are the assistant's reading of the PDFs (`geocode_source_check.json`), not owner-approved.
  - The other 20 accepted geocodes have not been cross-checked against their PDFs. Of the 4 that were checked, 2 were false matches. (Superseded 2026-12-16: all 24 checked; 10 confirmed, 6 wrong, 8 unclear.)
- **Layout at 1440 / 1024 / 768 / 375 px** — Browser-verified on the final CSS. Screenshots are in [screenshots/2026-12-15/phase6](screenshots/2026-12-15/phase6).
  - The command bar is one 52 px row at 1440 and wraps to 91 px at 1024.
  - Layers is a 78 × 33 px collapsed pill under "Fit city" and no longer covers the map.
  - When open, the panel ends above the legend at every width: 12 / 16 / 8 / 12 px gap at 1440 / 1024 / 768 / 375.
  - The tab labels (Fleet, Dispatch, KPIs, Signal timings) never wrap; tab-row overflow is 0 at every width.
  - No page-level horizontal overflow at 768 or 375.
  - The road layer, the facility layers (145 markers or clusters on desktop, 56 at 375) and the 2 signal-plan junctions render at every width.
- **Copy changes made to fit one row** (superseded 2026-12-16: all four were reverted to the full wording):
  - The command-bar label "Incident type" is now "Type", with a tooltip giving the full label.
  - The severity option "Automatic" is now "Auto".
  - The tab "Dispatch & routes" is now "Dispatch".
  - The strategy select is capped at 160 px, so "Smart (severity + traffic)" is shown truncated with an ellipsis.

## End-to-end lifecycle (browser, real engine; database steps blocked)

Screenshots: [screenshots/2026-12-15/phase7-lifecycle](screenshots/2026-12-15/phase7-lifecycle). Observed through the app's UI and a second read-only WebSocket client. Steps 5–7 and 10–12 use incident 6. Steps 8–9 use a second reported incident (9), opened while its unit was still on the way.

| # | Step | Result |
|---|---|---|
| 1–4 | Start app, connect, load city map, stations and fleet | E2E-verified: "Connected", 9 stations, 18 units, OSM tiles |
| 5 | Report an incident (map click) | E2E-verified: `POST /incidents` → 201; incident 6 (cardiac, severity 3), sim 4070 s |
| 6–7 | Assign a unit, unit becomes busy | E2E-verified: Ambulance 6 `en_route` at 4080 s |
| 8 | Route and ETA | E2E-verified with incident 9 (cardiac, Unit 1). The detail panel showed "ETA 15 min 39 s" while the unit was assigned, and the blue route line ran from the unit to the incident (`08-route-and-eta.png`). Incident 6's planned ETA, 830.9 s, was seen only on the WebSocket, because its card was opened after arrival |
| 9 | Vehicle movement | E2E-verified: 10 samples over 260 simulated seconds. Unit 1 moved along the route (12.95427, 77.57999 → 12.98286, 77.57284), and the panel ETA counted down 13 min 49 s → 9 min 29 s, matching the server's `eta_s` each time (`09-unit-moving-eta-counting-down.png`). Incident 6's unit also logged 18 positions on its return trip |
| 10 | Arrival | E2E-verified: incident and unit `on_scene` at 5110 s, at the incident's coordinates |
| 11 | Complete the incident | E2E-verified: incident left the open list; the detail panel shows "closed" |
| 12 | Unit available again | E2E-verified: `returning` → `idle` at 7150 s, at its start point |
| 13 | Persisted incident and dispatch | **Blocked**: `DATABASE_URL` not set (2026-12-16: now set, but authentication fails for role `emergency_app`) |
| 14 | KPIs update | E2E-verified: average response 15.9 → 16.3 min and busy 9 → 8 between two reads; the panel matches `/kpis` |
| 15 | Results page shows persisted runs | **Blocked**: `DATABASE_URL` and `RESULTS_SOURCE=gowthami` not set (2026-12-16: now set, but authentication fails for role `emergency_app`). The page shows an honest empty state; `/results` → 200 with no runs |
| 16 | WebSocket reconnection | E2E-verified: API stopped → "Disconnected, retrying"; API restarted → "Connected" within 34 s, no page reload. The engine restarts from a new run, so simulation state does not survive a server restart |

Failed requests: checked after a fresh reload and a pass through every side tab, the six optional layers, the Results page and back. The browser recorded 60 resource requests, 0 with status < 200 or ≥ 400. The API calls (`/signal-timings`, `/facilities`, `/results`) all returned 200.

Console on that load: no uncaught errors. Recharts logs a development-only `defaultProps` deprecation warning (third-party). Earlier "WebSocket connection failed" entries come from the deliberate API restarts.

## Not verified or blocked

- **OpenCity PDF licence: not verified, blocked.**
  - The only check was on 2026-12-06: the dataset page returned HTTP 403 to automated access (`data/signals_provenance.json`).
  - It was not re-checked here, because a fetch is an external call that needs the owner's approval. (Superseded 2026-12-16: re-checked read-only; Cloudflare 403 on the page and the API.)
  - The PDFs are left out of the package until the licence is confirmed.
- **Database:**
  - Read-only schema, `v_open_incidents`, `mark_busy()` / `trg_busy` and index checks: blocked on `DATABASE_URL` (2026-12-16: authentication fails).
  - Lifecycle steps 13 and 15: blocked on `DATABASE_URL` and `RESULTS_SOURCE=gowthami` (2026-12-16: authentication fails).
  - Gowthami's DB tests: blocked on `TEST_DATABASE_URL` plus SQLAlchemy and psycopg2. (Superseded 2026-12-16: `68 passed`.)
- **Clean-checkout first run** (superseded 2026-12-16, see above): never tested. Building the city graph and ALT cache from a fresh copy may need a network download.
- **Canonical Ryan engine: decided 2026-12-15.**
  - The owner chose `ryan-engine-head`: the read-only export of commit `980e6d6` from the local copy, `traffic-simulator_capstone`.
  - Every Ryan-gated test above ran against it.
  - `C:\dispatch\ryan-engine` is the packaged copy and is identical to it by SHA-256 (all 81 files). The only addition is `SOURCE.txt`.
