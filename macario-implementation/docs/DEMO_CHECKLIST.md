# Demo checklist

## The day before
- [ ] `pytest` passes (note the count in TESTING.md).
- [ ] `npm run build` in `frontend/` passes.
- [ ] Laptop on mains power; sleep disabled; browser zoom 100 %.
- [ ] Map tiles need internet (OpenStreetMap). If the venue Wi-Fi is unreliable, keep the screen
      recording from a rehearsal as a backup.
- [ ] Know which engine you are showing: the **"Fake engine"** badge means the development stand-in.
      Don't present its numbers as results.

## Start (two terminals)
```powershell
.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8000
```
```powershell
cd frontend; npm run dev
```
Open http://localhost:5173. The header should say **● Connected**.

## Script (about 5 minutes)
1. **Map**: stations (H/F/P squares), units coloured by type, signals cycling, congestion lines.
2. **Speed 60×**: the clock jumps and units move; at 08:00–10:00 the congestion builds (rush hour).
3. **Report an incident**: choose `cardiac`, severity 5, click the map. A toast appears, and a unit
   turns en route with its route drawn.
4. **Add a jam** on that route (click mode "jam"). With *smart*, the unit re-plans at the next
   junction.
5. **Green corridor**: hover the signals ahead of an en-route unit; they show GREEN (green corridor).
6. **KPIs**: the average response line and the busy/waiting chart update live.
7. **Strategy → naive** (confirm): a new run starts and the charts reset. Explain FIFO plus nearest
   unit versus severity-first plus travel time.
8. **Results tab**: per-strategy bars, or the honest empty state if the database isn't connected.
9. **Pause**: everything freezes, and a POST still works (e.g. add an incident while paused).

## If something goes wrong
| Symptom | Fix |
|---|---|
| "○ Disconnected — retrying" | API not running or wrong port; the page reconnects by itself once it is up. |
| CORS error in console | Dashboard opened from a port not in `CORS_ORIGINS`. |
| Blank map tiles | No internet; the simulation still runs, and the markers are still drawn. |
| `vite` fails with `spawn ... esbuild.exe ENOENT` | Folder path longer than 260 characters on Windows. Move the project to a shorter path (e.g. `C:\dev\emergency-sim`). |
