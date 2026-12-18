# Interface contracts (Macario's side)

This file lists every boundary between Macario's code and the rest of the team. It follows the team
guide's "Team rules and contracts" section; anything marked **PROPOSAL** is not in the guide yet
and needs team agreement before integration.

## 1. Entities — `app/sim/entities.py` (Macario provides, Ryan + Gowthami use)

| Name | Shape |
|------|-------|
| `Vehicle` (abstract) | `unit_id, unit_type, speed_factor, home_node, current_node, status, path, path_index, edge_time_left, edge_time_total, incident_id` |
| lifecycle | `assign(incident_id, path)`, `arrive()`, `start_return(path)`, `finish_return()`, `is_free()` |
| subclasses | `Ambulance` 0.75, `FireEngine` 0.80, `PoliceCar` 0.70 (`unit_type` = `ambulance`, `fire_engine`, `patrol_car`) |
| factory | `make_vehicle(unit_type, unit_id, home_node)` |
| `Incident` | dataclass: `incident_id, type_name, required_unit_type, severity, node_id, lat, lon, reported_at, status, assigned_at, arrived_at, db_id` |
| `Station` | dataclass: `station_id, name, type, lat, lon, node_id` (+ `unit_type` property) |

Behaviour Ryan can rely on:
* Status only moves `idle → en_route → on_scene → returning → idle`. Anything else raises
  `InvalidTransitionError` (a `ValueError`) and **leaves the vehicle unchanged**.
* `assign` / `start_return` validate the path (`InvalidRouteError`, a `ValueError`): non-empty list of
  ints, starting at `current_node`; a return path must end at `home_node`.
* `status` is read-only (property). The engine may set `path`, `path_index`, `current_node`,
  `edge_time_left`, `edge_time_total` directly while moving or re-routing.
* `Incident` rejects severity outside 1–5, unknown unit types/statuses and impossible coordinates.

## 2. Traffic — `app/sim/traffic.py` (Macario provides, Ryan uses)

```
TrafficModel(graph, seed, day_type="weekday", jams_per_hour=6.0, n_signals=40)
    signals: dict[int, Signal]
    congestion(u, v, t) -> float            # always >= 1.0
    update(t) -> set[(u, v)]                # roads whose factor moved > 20 %; also steps signals
    add_jam(u, v, factor, minutes, t)       # ValueError: unknown road, factor not in [1, 10], minutes not in (0, 240]
    signal_penalty(node, t) -> float        # 8 s at RED/AMBER, 0 at GREEN or no signal
    preempt(nodes)                          # hold these GREEN, release all others; call every tick
    congested_edges(min_factor=2.0) -> [(u, v, factor)]
    signal_states() -> [(node, state)]      # extra helper for snapshots
corridor_nodes(graph, vehicles, signals, radius_m=300) -> [node]   # helper used by the fake engine
```

* Graph requirement: only `graph.adj[u][v] = (length_m, base_s)` — Ryan's RoadGraph already has it.
* `update(t)` must be called with non-decreasing `t` (raises otherwise).
* Same `seed` ⇒ identical congestion, jams and signal offsets. No global `random` state is touched.
* Rush hour: `1 + day_scale · sensitivity · (1.0·bump(h, 9.0, 4) + 1.2·bump(h, 18.5, 5))`,
  half-cosine bumps, `day_scale` 1.0 weekday / 0.5 weekend, sensitivity per road in [0.5, 1.5].
* Signals: RED 30 s → GREEN 30 s → AMBER 5 s, seeded offsets in [0, 65) s, only at junctions with ≥ 3
  outgoing roads.

## 3. Engine — consumed by the API (follows Ryan's SimulationEngine)

The server follows Ryan's real engine API (`sim/engine.py`). Checked at start-up by
`app/adapters/contracts.py::check_engine`:

```
Engine: now_s (attribute), tick(dt) -> None, snapshot() -> dict (snapshot contract),
        report(lat, lon, type_name="cardiac", severity=None) -> int,
        add_jam(lat, lon, factor=4.0, minutes=15), records() -> list, response_times() -> list[float]
```

* Ryan's engine has `tick`, `snapshot`, `now_s`, `records`, `response_times`. `report` wraps his
  `report(Incident)`: the adapter builds the `Incident`.
* **Not engine methods:** pause, resume, speed, run and drain. Ryan keeps pause and speed in his
  `SimulationClock`. The server keeps them in `SimState` and calls `tick(speed * tick_real_s)` every
  real tick, as the clock does.
* Engines: `ENGINE=fake` (FakeEngine, synthetic grid) and `ENGINE=ryan` (`app/adapters/ryan_engine.py`,
  needs `RYAN_REPO` = the folder with Ryan's `core/` and `sim/`).
* Ryan's engine has no routes, congested roads, signals or waiting-incident list; the adapter returns
  empty lists for those. Incident types map to Ryan's four types (`INCIDENT_MAP` in `ryan_engine.py`).
* `start_hour` is not applied to Ryan's clock (his simulation starts at time 0). `use_ml` and `db` are
  ignored by both engines for now.
* `set_speed` range (0, 600] is validated by the API, which returns HTTP 422 on bad input.

**Strategy switch from the dashboard.** `POST /control {"action": "strategy", "strategy":
"naive"|"smart"}` cancels the loop and builds the engine again with the new strategy, keeping speed
and pause state.

## 4. Snapshot — engine → WebSocket → browser

Exactly the guide's JSON; enforced by `app/sim/snapshot.py::validate_snapshot` and
`tests/test_snapshot_contract.py`. **Coordinates are `[lat, lon]`.**

```json
{
  "sim_time": 30600.0, "speed": 10, "paused": false, "strategy": "smart",
  "stations":  [{"id": 1, "name": "...", "type": "hospital", "lat": 12.9301, "lon": 77.5838}],
  "units":     [{"id": 4, "type": "ambulance", "status": "en_route", "lat": 12.9312, "lon": 77.5861, "incident_id": 17}],
  "incidents": [{"id": 17, "type": "cardiac", "severity": 5, "status": "assigned", "lat": 12.9354, "lon": 77.5902}],
  "routes":    [{"unit_id": 4, "coords": [[12.9312, 77.5861], [12.9320, 77.5870]]}],
  "congested": [{"coords": [[12.9290, 77.5800], [12.9295, 77.5812]], "factor": 3.4}],
  "signals":   [{"node": 2481, "lat": 12.9330, "lon": 77.5850, "state": "GREEN"}],
  "kpis": {"avg_response_min": 6.8, "units_busy": 7, "incidents_waiting": 2, "closed": 31}
}
```

Extra keys are allowed (the FakeEngine adds `engine`, `corridor`, `reroutes`); the dashboard shows the
"Fake engine" badge only when `engine == "fake"` and the green-corridor note only if `corridor` exists.
`incidents` contains open incidents only (status ≠ `closed`).

## 5. Trip log (engine → Gowthami's ML dataset)

`route_km, n_junctions, hour, is_weekend, mean_congestion, n_signals, unit_type, astar_eta_s,
actual_eta_s, strategy, seed` — one dict per finished trip. The FakeEngine produces the same keys
(`astar_eta_s` there is a Dijkstra estimate), so Gowthami can test her pipeline before Ryan's engine
lands. Do **not** train the real model on FakeEngine trips.

## 6. Results and hotspots (Gowthami provides)

* `/results` calls the function named in `RESULTS_SOURCE` (e.g. `app.db.crud:kpis_by_strategy`), in a
  worker thread, and returns its rows as a list of dicts. If it raises, the API logs it and returns
  `[]`. The Results page charts every numeric column per `strategy`.
* `/hotspots` serves `data/hotspots.geojson` (must be a GeoJSON `FeatureCollection`, `[lon, lat]`).

## 7. REST / WebSocket

See [API_DOCUMENTATION.md](API_DOCUMENTATION.md).
