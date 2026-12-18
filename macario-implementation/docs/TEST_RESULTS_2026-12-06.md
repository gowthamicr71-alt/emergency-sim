# Test results, 2026-12-06 (local run, not pushed)

Every count below comes from a local run whose output is saved in the session scratch folder. Nothing here is a claim beyond those runs.

| Suite | Command | Result |
|---|---|---|
| Frontend unit tests | `npm test` (Vitest 2.1.9) in `frontend/` | 9 passed, 0 failed |
| Frontend production build | `npx vite build` | passes (chunk-size warning only) |
| Ryan-engine integration (Macario) | `pytest tests/test_ryan_engine.py` with `RYAN_REPO` | 14 passed, exit 0 |
| Macario backend, full | `pytest` in `backend/` with `RYAN_REPO` | 133 passed, exit 0 (after the route-cache change; 131 before, plus 2 new route-cache tests) |
| Gowthami, full (incl. real DB + real engine) | `pytest` in `backend/` with `RYAN_REPO`, `TEST_DATABASE_URL` (`emergency_sim_test`, PostgreSQL 16.2) | 68 passed, exit 0 |
| ALT validation vs original A* | `scripts/validate_alt.py` | 0 cost mismatches over 79 pairs per scenario |
| ALT dispatch benchmark (city graph) | `bench_dispatch_alt.log` | simulated hour 14.4 s wall; tick mean 3.47 ms, p99 2.0 ms, max 2.21 s; worst snapshot 408 ms |

## Route-cache change (after the ALT adapter)

One simulated hour, city graph, rate 6 per hour, smart strategy, headless engine (`measure_routes.py`, scratch):

- Route searches in the hour: 12 (dispatch-time searches only). Before the change, every junction a unit crossed also ran a search.
- Snapshot: mean 0.4 ms, median 0.1 ms, max 196 ms.
- Tick: mean 2.5 ms, max 2,165 ms. The max is still unexplained. It is probably in dispatch (the smart strategy searches per candidate unit), but I have not profiled it yet.

The earlier benchmark (a different scenario) reported snapshot max 408 ms and tick max 2.21 s, so the numbers are not directly comparable.

## Browser checks (built-in browser and headless Chrome)

- Mobile 375 px: no page-level horizontal overflow (scroll width 375 = viewport). The wide incidents table scrolls inside its own container.
- Tablet 768 px: no page-level horizontal overflow; every button has an accessible name; every select and input has a label.
- Desktop 1440 px: console errors 0 on load (after adding a favicon, which removed the only 404).
- Screenshots saved under `docs/screenshots/after/`: live desktop, full Bengaluru map, incident details, fleet, results (empty state), mobile 375.

## Not verified yet

- Memory: backend working set 121 MB now; peak 3,370 MB, not yet attributed (likely city-graph load at startup).
- Accessibility: keyboard tab navigation and labels checked; contrast ratios and a full WCAG 2.2 AA audit not run.
- Results page shows the empty state; `RESULTS_SOURCE` is not connected to the database in this build.
- End-to-end lifecycle test (12 steps) not written or run.
- Route-cache signature fix not made.
- Tick outlier: now explained by measurement. Route searches during smart-strategy dispatch account for about 92% of
  tick time; the 6.3 s maximum is eight searches in one tick. See [TICK_PROFILE.md](TICK_PROFILE.md). Not yet fixed.
- Engine memory: measured at 1,464 MB after build (profiling process only). See [TICK_PROFILE.md](TICK_PROFILE.md).
