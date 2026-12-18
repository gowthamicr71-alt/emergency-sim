# Master checklist

Status vocabulary. A requirement is only complete when every level it needs is met:

- **implemented**: code or data exists.
- **unit-tested**: automated tests of the unit pass.
- **integration-tested**: the parts work together (script, API, or backend run).
- **DB-verified**: the rows in PostgreSQL were checked.
- **browser-verified**: the page was opened in the browser pane and checked.
- **E2E-verified**: the full lifecycle passes end to end.
- **blocked**: stopped by something outside this work (named in the row).
- **not started**.

Date of this snapshot: 2026-12-07. Nothing has been committed or pushed. Ryan's original files and the GitHub repository were not changed.

| # | Requirement | Status | Evidence | Gap / next step |
|---|---|---|---|---|
| 1 | Signal PDFs: extract all 124 | implemented (text 121, no text 3; 3 of these covered by visual transcription) | `data/processed/traffic_signals/extraction_report.json` | none |
| 2 | Junction inventory cleaned, unresolved list | implemented | `docs/SIGNAL_JUNCTION_INVENTORY.md`, `data/processed/traffic_signals/junction_inventory.json` (245 junction entries, 0 with coordinates) | 23 names not confirmed by a header; 3 names look truncated ("100", "Krishna Flou", "Ittamadu unctions") |
| 3 | Signal timings: automatic parse | partial: 30 PDFs parsed_ok, 69 parsed_partial, 21 needs_review | `data/processed/traffic_signals/parsed_timings.json`; root cause in the inventory doc | 21 needs_review PDFs need visual transcription, with the cycle column read from the image (text layer lacks it) |
| 4 | Signal timings: visual transcriptions | partial: 4 PDFs (single reviewer, not independently checked) | `data/processed/traffic_signals/manual_transcriptions.json` | second reader needed; Gurugunta Palya column assignment flagged |
| 5 | Signal timings API and tab | implemented, unit-tested (backend 2, frontend 5), browser-verified (5 junction tables render; duplicate-key bug found and fixed) | `backend/app/signal_timings.py`, `frontend/src/components/SignalTimings.jsx` | — |
| 6 | Signal geographic matching and map layer | blocked: no coordinates in any source PDF | inventory doc (0 of 245) | needs owner approval for a geocoder (Nominatim not used) or coordinates from the owner |
| 7 | Signal adapter and simulation integration | not started for the simulation: Ryan's engine has no signal phases | — | document as unsupported unless the owner asks for a phase model |
| 8 | Facilities (hospitals, police, fire): OSM reference layer, one toggle per category with counts and legend | implemented, integration-tested (`/facilities` returns 1,283), browser-verified (category toggles ON, markers visible at fit view; Fit-city click no longer reports an incident), unit-tested (LayerPanel) | `data/facilities_osm.geojson`, `data/facilities_provenance.json`, `backend/scripts/build_facilities_osm.py` | "hospital" is the OSM `amenity=hospital` tag and includes clinics and pharmacies (sampled); not a verified census; not the 9 stations or 18 units |
| 9 | Ryan engine: canonical copy | decision pending owner | `docs/RYAN_ENGINE_COMPARISON.md` (recommends the archive `Downloads\emergency-sim-main.zip`; scratch copy is byte-identical) | owner must confirm; both copies preserved |
| 10 | Hotspots on real-engine incidents | implemented, DB-verified input (193 completed incidents) | `data/hotspots_summary.json`, `data/hotspots.geojson` | DBSCAN: 0 clusters, 193 noise at eps 300 m, min_samples 5; reported as is, parameters not tuned; K-Means k=3 kept |
| 11 | Experiment persistence (12 runs) | DB-verified (earlier session; incidents = dispatches = arrivals = completions; 0 open dispatches) | session log | — |
| 12 | Results page populated | browser-verified earlier with the DB; **currently blocked** for the live backend | docs screenshot `05_results_analytics_1440.png` | `/results` returns 503: `DATABASE_URL` is not set in this environment (see E2E) |
| 13 | ALT validation on the real map | integration-tested: 200 of 200 pairs agree exactly in each of 3 scenarios; mean 8.2× fewer settled nodes, 2.7× faster | `docs/ALT_VALIDATION.json`, `backend/scripts/validate_alt_real_map.py` | unreachable-pair case not covered by these scenarios |
| 14 | City-wide ETA data | in progress: 11 of 32 runs at last check (background) | `city_trips.log` (scratchpad) | wait for the job to finish; then train |
| 15 | City-wide ETA model, baselines, report | not started | — | train only on `data/city_wide/trips.csv`, never on the legacy station-area file |
| 16 | Tick outlier | measured and explained: route searches during smart dispatch, about 92% of tick time; max 6.3 s | `docs/TICK_PROFILE.md`, `docs/benchmarks/tick_profile.json` | not fixed; re-measure after any change |
| 17 | Memory | measured for the profiling process: 1,464 MB after build; the earlier 3.5 GB figure is not reproduced and not used | `docs/TICK_PROFILE.md` | server-process memory not measured |
| 18 | Frontend component tests | unit/component-tested: 18 tests pass across 3 files; production build passes | `frontend/src/**/*.test.jsx`, `frontend/src/test-setup.js` | responsive: no page-level horizontal overflow at 768 and 1024 px (browser-verified today; 375 and 1440 checked earlier). Accessibility: keyboard and labels checked earlier; WCAG 2.2 AA contrast audit not run |
| 19 | E2E lifecycle | **partly E2E-verified**: health, start, incident, dispatch with ETA, en route with route, countdown, arrival, KPIs all PASS; `/results` **blocked** (503, `DATABASE_URL` not set) | `backend/scripts/e2e_lifecycle.py` run output | set `DATABASE_URL` in the backend environment and rerun; the script's hotspot check comes after `/results` and was not reached in this run |
| 20 | Documentation (README sections, architecture, test results) | partly: `docs/TEST_RESULTS_2026-12-06.md` updated; this checklist, `TICK_PROFILE.md`, `SIGNAL_JUNCTION_INVENTORY.md` added | docs folder | README sections, ETA method, KPI method, limitations still to write |
| 21 | Three clean ZIP packages | not started | — | exclude `.venv`, `node_modules`, caches, `.env`; keep Ryan originals and archives untouched |
| 22 | Final A–J report | not started | — | after items 14–15, 19, 20, 21 |
