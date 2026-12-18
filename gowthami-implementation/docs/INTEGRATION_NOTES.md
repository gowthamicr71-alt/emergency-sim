# Integration with Ryan's engine (Gowthami's side)

Code: `backend/app/integration/ryan_adapter.py`. Tests: `backend/tests/test_integration_adapter.py` (no
Ryan code needed) and `backend/tests/test_ryan_integration.py` (runs his `SimulationEngine`; skipped unless
`RYAN_REPO` names the folder that contains his `core/` and `sim/`).

## What was run

- Ryan's `core/` and `sim/` import in Gowthami's virtual environment (numpy only).
- A 8 x 8 synthetic grid, his `place_stations`, `build_fleet`, `TrafficModel`, `IncidentGenerator`,
  `SmartStrategy`, `PriorityPolicy` and `SimulationEngine`, with our `RyanEtaPredictor` as the ETA hook
  and our `TripLogRecorder` as the recorder. 2 simulated hours, 8 arrivals, 0 ETA fallbacks (the saved
  model loaded and was used).
- Not run: his real road map (his loader downloads OpenStreetMap), his database layer (`db/`), his server.

## Mapping

| Ryan | Gowthami model / trip log |
|---|---|
| `UnitType.AMBULANCE / FIRE_ENGINE / POLICE_CAR` | `ambulance / fire_engine / patrol_car` (one-hot columns) |
| `route.total_time_s` | `astar_eta_s` |
| sum of road lengths on the route | `route_km` |
| number of roads on the route | `n_junctions` (**assumption**: the training data may count junctions differently) |
| mean `traffic.congestion_factor` over the route | `mean_congestion` |
| (no signals in Ryan's graph) | `n_signals = 0` |
| `incident.reported_at` | `hour`, `is_weekend` (**assumption**: day 0 is a Monday; the hook gets no clock, so the report time stands in for dispatch time) |

If the model is missing, the features are incomplete, or the prediction is not finite, the hook returns
Ryan's own estimate, `route.total_time_s * unit.speed_factor()`, and counts the fallback.

## Open issues

1. **Speed factor.** Ryan's engine multiplies the route time by the unit's emergency speed factor. The
   model's target is `actual_eta_s - astar_eta_s` from the fake engine, which may or may not include a speed
   factor. The hook returns the model value without applying the factor. Check against the fake engine before
   trusting the ETA numbers.
2. **Training data is fake-engine data.** `eta.joblib` must be retrained from trips recorded on Ryan's map before
   its predictions mean anything there.
3. **Trip log has no unit type.** `DispatchRecord` does not carry it, so `unit_type` is blank in the CSV.
4. **Runner not switched over.** `scripts/run_headless.py` still uses Gowthami's own generator and the fake engine.
5. **Long paths on Windows.** Loading the model from the project's full path failed with `WinError 206` (the
   scikit-learn DLLs). Running from a short drive letter (`subst`) worked. The hook falls back safely when the
   model cannot load, so the simulation keeps running.
