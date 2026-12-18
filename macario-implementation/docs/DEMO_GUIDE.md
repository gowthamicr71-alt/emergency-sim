# Demo guide: Emergency Dispatch & Traffic Routing Simulator (Bengaluru)

Rehearsed in the browser on 2026-12-18 at 1440 px wide; screenshots are in [screenshots/2026-12-18](screenshots/2026-12-18). Every number below comes from a run or test on 2026-12-15 to 2026-12-18, with its source named.

## 1. Before you start (5 minutes before)

- Plug in the laptop and turn off sleep. A sleeping PC stops the simulation and the server.
- The browser needs internet for the map tiles. The backend needs no network: the road map is cached in `C:\dispatch\CAPSTONE-PROJECT\maps-cache` (238 MB).
- PostgreSQL must be running, with `DATABASE_URL` in your Windows user settings. It's only needed for the Results page.

## 2. Start commands (two PowerShell windows)

**Window 1: backend** (Ryan's engine, city-wide fleet, Results from the database). Wait for `Application startup complete` (about 30–60 s while the city graph loads):

```powershell
powershell -ExecutionPolicy Bypass -File C:\dispatch\CAPSTONE-PROJECT\macario-implementation\scripts\start_demo_api.ps1
```

**Fallback, if the city-wide fleet is slow:** stop it with Ctrl+C and start the 9-station fleet instead:

```powershell
powershell -ExecutionPolicy Bypass -File C:\dispatch\CAPSTONE-PROJECT\macario-implementation\scripts\start_demo_api.ps1 -Fleet baseline
```

**Window 2: frontend.** Then open http://localhost:5173 (the overview page with the globe) and click **Open the live simulator**, or go straight to http://localhost:5173/simulator. The Results page is also at http://localhost:5173/results:

```powershell
npm --prefix C:\dispatch\CAPSTONE-PROJECT\macario-implementation\frontend run dev -- --port 5173 --strictPort
```

If the dashboard says **The simulation server isn't running**, window 1 is not ready yet; it connects by itself once it is. Quick check: http://localhost:8000/health should show `"ok":true,"engine":"ryan"`. The top right of the dashboard should say **Connected**, and the subtitle should read **"Bengaluru · Ryan's simulation engine"**.

## 3. Demo order: what to click and what to say

| # | Click | Say | Screenshot |
|---|---|---|---|
| 0 | Optional: start on http://localhost:5173, scroll the overview, then click **Open the live simulator** | "This is the project overview; the live simulator is one click away." | — |
| 1 | On /simulator, press **Fit city** | "This is Bengaluru's real road network from OpenStreetMap: 199,287 junctions and 496,809 road segments. The simulation is Ryan's engine, unmodified." | `03-city-fleet-clustered.jpg` |
| 2 | Point at the dark squares; Fleet tab | "These are 846 dispatch bases: every OSM police and fire station, plus 682 named hospitals, one unit each. One unit per base is our simulation assumption, not real deployment data. Dark squares are clusters of bases and idle units." | `03-city-fleet-clustered.jpg` |
| 3 | Set **Incident type: Fire**, keep **Map click: Add incident**, click the map | "I report a fire. The dispatcher picks the unit that would arrive first, using live traffic." | `04-city-fleet-dispatch.jpg` |
| 4 | Click the incident card in the queue | "Here is the assigned fire engine, its route on the road network, and the ETA, about 4–5 minutes in the rehearsal." | `05-route-and-eta.jpg` |
| 5 | Wait about 10 s at 10× | "The engine moves along the route; the ETA counts down from the server's live estimate." | `06-unit-moving-eta-counting-down.jpg` |
| 6 | Wait until **On scene** | "Arrival: the unit is on scene at the incident's position." | `07-arrival-on-scene.jpg` |
| 7 | Set **Speed 60×** for about 30 s, then back to **10×** | "After the scene time, the incident closes and the unit drives back to its base and becomes available again." | `08-completed-units-available-again.jpg` |
| 8 | **KPIs** tab | "Live KPIs: average response, units busy, incidents waiting, and closed incidents, by simulated hour." | `09-live-kpis.jpg` |
| 9 | **Layers** → turn off Emergency units and Stations; turn on Traffic signals, Signal plan junctions and Hotspots | "219 traffic signals from OpenStreetMap; the one junction whose timing plan we confirmed against the police PDF (Navrang, the T marker); and three incident hotspots from K-Means." | `10-signals-and-hotspots.jpg` |
| 10 | **Layers** → Hospitals, Police stations, Fire stations on; Stations on | "Reference facilities are round clusters; our dispatch bases are dark squares, so they are never confused." Then switch the facility layers off again | `11-facility-layers-vs-fleet.jpg` |
| 11 | **Results** at the top | "These are 32 stored experiment runs in PostgreSQL: 8 seeds, naive versus smart, at the normal rate of 6 incidents per hour..." | `01-results-rate6-operational.jpg` |
| 12 | Scroll down | "...and an overload stress test at 25 per hour, which is labelled as such. That is not normal operation." | `02-results-rate25-overload.jpg` |

## 4. Key numbers

**Tests** (exact summary lines; which copy of the code ran is in brackets)
- Macario backend, full suite with Ryan's engine and the city map, after the 2026-12-18 fleet changes: `140 passed, 1 warning in 575.64s (0:09:35)` (main tree, `C:\dispatch\CAPSTONE-PROJECT`, network blocked).
- Macario backend without Ryan (fast check): `114 passed, 26 skipped, 1 warning in 7.00s` (main tree, 2026-12-18).
- Frontend (Vitest): `Tests 25 passed (25)` (main tree, after the 2026-12-18 changes).
- Gowthami, without a database: `54 passed, 14 skipped in 5.30s` (main tree, 2026-12-18). Her database tests: `68 passed, 600 warnings in 185.15s` (2026-12-16, test database).

**Results** (`emergency_sim`, 32 runs, 3,838 incidents, 3,826 dispatches; Results page, DB-verified)

| Rate | Strategy | Avg response | 90th percentile | Within 8 min |
|---|---|---|---|---|
| 6/h (operational) | naive | 15.23 min | 24.44 min | 17.8 % |
| 6/h (operational) | smart | 15.31 min | 24.80 min | 17.6 % |
| 25/h (**overload**) | naive | 268.39 min | 489.63 min | 0.9 % |
| 25/h (**overload**) | smart | 262.59 min | 482.22 min | 1.0 % |

- **Naive vs smart at rate 6:** no significant difference. Paired over 8 seeds, the mean difference is −0.07 min, 95 % CI −0.27 to 0.12, p = 0.39 (`data/city_wide_head/kpis.json`). Say this honestly: with 9 stations clustered in south Bengaluru, the nearest unit is usually also the fastest.
- **Reproducibility:** the 32-run matrix on Ryan's canonical engine (commit 980e6d6) is byte-identical to the earlier run: 32 of 32 runs and 3,286 of 3,286 trips match.
- **ALT routing:** 200 of 200 route pairs give exactly the same cost as Ryan's A* in each of 3 traffic scenarios, with 8.2× fewer settled junctions and 2.7× faster on average (`docs/ALT_VALIDATION.json`).
- **Smart dispatch shortlist (city fleet):** on 250 incidents it chose the same unit as the full 846-unit search every time, 250 of 250 (`docs/NEAREST_K_VALIDATION.json`).
- **ETA model:** a random forest correction on 1,648 trips has a test error (MAE) of 25.6 s, against 15.6 s for Ryan's own estimate (`models/city_wide_head/eta_metrics.json`). **The ML model does not beat the engine's own estimate:** present it as a tested baseline, not an improvement.
- **Hotspots:** K-Means found 3 clusters in 193 closed incidents. DBSCAN (300 m, 5 points) found 0 clusters, because incidents are spread out.

**Data sizes:** road graph 238 MB, ALT index 38 MB, 1,283 OSM facilities (1,119 hospitals, 142 police, 22 fire), 219 OSM traffic signals, 24 signal-timing junctions checked with 1 confirmed on the map.

## 5. What to avoid showing

- **All layers at once over the city fleet.** It is cluttered; show facilities with units hidden or zoomed in.
- **Strategy switch during the live demo.** With the city fleet it took 34–36 s in the rehearsal, and it restarts the simulation from 00:00, which clears the incidents on screen. If you want to show it, do it first, before reporting incidents. Otherwise explain it and show the Results page.
- **"Smart is faster"** is not supported by the results at rate 6. Say "no significant difference".
- **The ML ETA as an improvement.** It is not better than the engine's estimate.
- **Signal timings as simulated.** Signals are shown, but Ryan's engine does not simulate signal phases.

## 6. Honest limitations

- One unit per facility in the city fleet is an assumption. The 9 baseline stations are illustrative.
- The 32 stored experiments use the 9-station fleet. The city-wide fleet is in the live demo only.
- Live incidents from the dashboard are **not** saved to the database. The database holds the batch experiment runs.
- Rate 25 runs did not drain within the 8-hour horizon. The database answers queued incidents after the horizon, which is why its rate-25 averages are higher than the CSV's.
- Only 1 of 24 signal-timing junctions is placed. 14 are wrong or unclear and wait for the owner's check (`docs/SIGNAL_JUNCTION_INVENTORY.md`).
- No construction-zone data.

## 7. Future work

1. Run the city-wide 32-run experiment, with the city fleet and both rates.
2. Save live incidents to the database: a writer in Macario's adapter, with a test.
3. Confirm the 14 unconfirmed signal junctions against the PDFs and place the confirmed ones.
4. Rerun full-cycle utilisation for 8 seeds × 8 hours. The earlier run was stopped when the PC slept.
5. Real fleet sizes per station, if a source becomes available.
