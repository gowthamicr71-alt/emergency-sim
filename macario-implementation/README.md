# Emergency Dispatch & Traffic Routing Simulator — Macario's part

Traffic model, traffic-signal state machine, vehicle/incident/station entities, FastAPI server
(REST + WebSocket), engine adapter and the React + Leaflet + Recharts dashboard.

This folder is **self-contained**: it runs and is tested without Ryan's engine or Gowthami's
database. A clearly labelled **FakeEngine** (development stand-in, not Ryan's engine) drives the
server until integration; see [docs/INTEGRATION_GUIDE.md](docs/INTEGRATION_GUIDE.md).

## Quick start (Windows PowerShell, Python 3.12, Node 20+)

```powershell
py -3.12 -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```
```powershell
.venv\Scripts\python -m pytest
```
```powershell
.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8000
```
In a second terminal:
```powershell
cd frontend; npm install; npm run dev
```
Open http://localhost:5173. API docs are at http://localhost:8000/docs.

## One website: overview page and simulator (2026-12-18)

The frontend is one Vite + React app with three addresses (React Router, each page lazy-loaded):

| Address | Page |
|---|---|
| `/` | Project overview: the landing page with the 3D globe (three.js, GSAP, Lenis, Tailwind 4), ported from the Next.js site in `C:\dispatch\landing` |
| `/simulator` | The live dashboard, unchanged apart from a **Back to overview** link |
| `/results` | The same dashboard opened on its Results page |

- The landing page's code is in `frontend/src/landing/`. Its CSS, including Tailwind's base reset, is only in the landing chunk, and the links between the overview and the simulator are full page loads, so the dashboard never receives landing styles. Before and after the merge, the dashboard's computed styles match at 1440 and 375 px except for the new link.
- The 3D globe code (about 1 MB, 296 kB gzipped) loads only on `/`; Leaflet and the dashboard load only on `/simulator` and `/results`.
- Without the backend, `/simulator` shows **The simulation server isn't running** with the start command, and retries. The browser itself logs one failed WebSocket connection per retry; the page cannot suppress that.
- The Docker image serves all three addresses through `frontend/nginx.conf` (single-page fallback to `index.html`).
- **Public site on Vercel.** The overview page is public at https://landing-pink-eight-27.vercel.app (deployed 2026-12-18). `frontend/vercel.json` makes Vercel build the app with Vite (`npm ci`, `npm run build`, output `dist`) and sends `/simulator` and `/results` to the app. Vercel hosts only the web pages, not the Python backend or Ryan's engine, so on the public site `/simulator` shows **The simulation server isn't running** and `/results` cannot load; run the backend locally for the live simulator. To deploy, link the `frontend` folder to the Vercel project (or set the project's root directory to `macario-implementation/frontend`), then run `npx vercel@latest deploy --prod` from `frontend`. `.vercelignore` keeps `node_modules`, `dist` and `.env` files out of the upload, and the root `.gitignore` keeps the local `.vercel/` link folder out of git.
- One-command demo start: `powershell -ExecutionPolicy Bypass -File scripts\start_demo_api.ps1` (see `docs/DEMO_GUIDE.md`).

Settings come from environment variables; see [.env.example](.env.example).

## Layout

```
backend/app/sim/entities.py     Vehicle hierarchy + lifecycle, Incident, Station
backend/app/sim/traffic.py      TrafficModel (rush hour, jams), Signal FSM, corridor_nodes
backend/app/sim/snapshot.py     the snapshot contract (pydantic)
backend/app/adapters/           engine contract + adapter (ENGINE / RESULTS_SOURCE)
backend/app/fake_engine.py      development stand-in engine on a synthetic grid
backend/app/main.py             FastAPI app: REST, WebSocket, lifespan, CORS
backend/tests/                  108 tests (entities, traffic, snapshot contract, API, fake engine)
frontend/src/                   App, MapView, Controls, IncidentPanel, KpiCharts, ResultsPage
data/                           stations.csv (illustrative), *.geojson (see data/README.md)
gis/                            QGIS guide (no .qgz: build it in QGIS, see project_setup.md)
docs/                           architecture, API, contracts, testing, integration, demo, slides outline
docs/diagrams/                  use_case, class_diagram, signal_fsm as .drawio + .svg
scripts/                        export_geojson.py, make_diagrams.py (standard library only)
tools/LoadTester.java           WebSocket/REST load tester (not compiled yet: no javac here)
docker-compose.yml              API + dashboard containers (not built yet: no Docker here)
```

## Honest status

Latest verified run: [docs/TEST_RESULTS_2026-12-15.md](docs/TEST_RESULTS_2026-12-15.md) (exact summary lines, the code copy each run used, the ALT benchmark, KPIs and the browser lifecycle; its first section is the 2026-12-16 update). Accessibility: [docs/ACCESSIBILITY_AUDIT_2026-12-16.md](docs/ACCESSIBILITY_AUDIT_2026-12-16.md).

| Item | Status |
|---|---|
| Backend tests | Unit/Integration-tested. Without `RYAN_REPO`: `113 passed, 24 skipped`. Ryan-gated + ALT with `RYAN_REPO`: `25 passed` |
| Frontend tests and build | Unit-tested: `Tests 25 passed (25)`; `npm run build` succeeds. On Windows with a long path, esbuild can fail with `ENOENT`; use a shorter folder |
| Dashboard in a browser | Browser-verified at 1440, 1024, 768 and 375 px (2026-12-15); redesign re-checked at 1440, 1280 and 1024 px (2026-12-16) with full labels ("Incident type", "Engine default", "Dispatch & routes", untruncated strategy) |
| Ryan's engine | E2E-verified live on his Bengaluru OpenStreetMap graph (199,287 nodes, 496,809 edges) as `ENGINE=ryan` (needs `RYAN_REPO`). Engine calls run in a worker thread behind one lock |
| Routing | ALT (12 landmarks) with A* fallback. Exact against Ryan's A* on 150 city pairs (max difference 0 s) |
| Road network layer | Browser-verified. Off by default; display only (`frontend/public/data/city-roads.geojson`, from the engine graph) |
| Stations / fleet | 9 operational stations, 18 units. Hospitals (1,119), police (142) and fire (22) are separate reference layers with their own toggles, clustered at city zoom (Browser-verified) |
| Signal timings | Unit-tested and Browser-verified. 47 junction tables transcribed from the OpenCity PDFs (single reviewer). All 24 geocodes were checked against their PDFs: 10 confirmed, 6 wrong, 8 unclear. Only a junction with a **confirmed** geocode and a timing table is placed, which is exactly 1 (Navrang Theatre Junction). Phases are not simulated. The PDFs are not packaged (licence not verified) |
| Gowthami's DB / Results page | **Blocked**: the saved `DATABASE_URL` fails password authentication for role `emergency_app`. The Results page shows an honest empty state; its loading and error states are Browser-verified |
| Diagrams | `.drawio` + `.svg` generated; **no PNGs** (export from draw.io if needed) |
| LoadTester.java, Docker | written, **not compiled or built** |

## Fleets: baseline (9 stations) and city-wide (846 stations)

`FLEET` picks which stations Ryan's engine loads (`ENGINE=ryan` only):

| `FLEET` | File | Stations and units |
|---|---|---|
| `baseline` (default) | `data/stations.csv` | 9 illustrative stations, 18 units. Used by the 32-run experiments and the database. |
| `city` | `data/stations_city.csv` | every OpenStreetMap police station (142) and fire station (22), plus 682 named hospitals: 846 stations, 1 unit each |

- **One unit per facility is a simulation assumption,** not real deployment data. OSM records where facilities are, not how many vehicles they have.
- **How hospitals were kept.** A hospital is kept only if it is named, the name says "hospital" or "nursing home", and it is not a clinic, pharmacy, lab or diagnostic centre, or a dental, eye, skin, physio, ayurveda, homeopathy or veterinary facility. The same name within 500 m counts once. Of 1,119 OSM hospitals, 682 are kept. The kept and excluded lists, with reasons, are in `data/stations_city_review.md`. Rebuild with `python backend/scripts/build_city_fleet.py`.
- **Smart dispatch shortlist.** With hundreds of units, comparing a route for every idle unit is slow. `SMART_SHORTLIST` (default 10) gives Ryan's unchanged `SmartStrategy` only the 10 nearest suitable idle units by straight-line distance (`nearest_k_smart` in `backend/app/adapters/ryan_engine.py`). If none of them can reach the incident, it falls back to all of them. With 10 or fewer candidates, as in the baseline fleet, the result is identical to Ryan's. `SMART_SHORTLIST=0` turns the shortlist off. How often the shortlist agrees with the full search is in `docs/NEAREST_K_VALIDATION.json`.
- **On the map,** stations and idle units cluster in dark squares, while reference facilities use round clusters. Moving units are never clustered.

## Map cache (not packaged)

- **What and where.** `ENGINE=ryan` uses Ryan's Bengaluru road graph at `maps-cache/city/cache/graph.graphml`, in the folder that contains this one. The path is fixed by `DEFAULT_MAP_CACHE` in `backend/app/adapters/ryan_engine.py`. The file is about 238 MB (199,287 junctions, 496,809 road segments). The ALT landmark index is built on first use and cached in `maps-cache/alt` (about 38 MB).
- **First run without the cache.** Ryan's loader downloads the graph from OpenStreetMap through the Overpass API (osmnx). That takes several minutes and needs network access. The tests never do this: the city-graph tests skip when the file is missing (`needs_map` in `backend/tests/test_ryan_engine.py`). To avoid the download, copy an existing `maps-cache` folder next to this one.
- **Attribution and licence.** Map data © OpenStreetMap contributors, available under the Open Database License (ODbL) 1.0: https://www.openstreetmap.org/copyright. The map tiles in the dashboard show the same attribution. If you share the cached graph or anything derived from it (for example `frontend/public/data/city-roads.geojson`), keep this attribution and the ODbL terms.

Windows note: if `npm run dev` fails with `spawn ...esbuild.exe ENOENT`, the folder path is longer
than 260 characters. Move the project to a shorter path.
