# Architecture (Macario's part)

```
 Browser (React + Leaflet + Recharts)                         frontend/
   App ── useSimSocket ──── WS /ws  (one snapshot per tick)
    │                       REST: /control /incidents /jams /results /hotspots
    ▼
 FastAPI server  backend/app/main.py                          thin layer, no simulation logic
   SimState ── engine + tick loop + clock   ConnectionManager ── broadcast to all sockets
    │  built by
    ▼
 Engine adapter  backend/app/adapters/engine_adapter.py       ENGINE=fake | module:function
    │                                   RESULTS_SOURCE=none | module:function
    ├── FakeEngine (backend/app/fake_engine.py)   ← development stand-in
    └── Ryan's Engine (app/sim/engine.py)         ← at integration
          uses
 Macario's simulation pieces  backend/app/sim/
   entities.py   Vehicle hierarchy, Incident, Station
   traffic.py    TrafficModel (rush hour, jams), Signal FSM, corridor_nodes
   snapshot.py   pydantic contract for the snapshot
```

Diagrams: [use case](diagrams/use_case.svg), [classes](diagrams/class_diagram.svg),
[signal FSM](diagrams/signal_fsm.svg) (editable `.drawio` files alongside).

## Key decisions

| Decision | Why |
|----------|-----|
| Engine chosen by a `module:function` string | The server never imports Ryan's or Gowthami's modules directly, so this folder runs and tests on its own today and switches to the real engine with one environment variable. |
| FakeEngine uses the real entities and traffic model | Demos and tests exercise Macario's actual code (lifecycle checks, jams, signals, green corridor), not a toy animation. |
| `async def` handlers only | Same thread as the tick loop ⇒ no locks and no race between a POST and `tick()`. |
| Pydantic snapshot model with `extra="allow"` | Catches contract drift in tests while letting the engine add fields. |
| Strategy switch = rebuild engine | Keeps Ryan's engine API unchanged; a run never mixes two strategies, which keeps the results comparable. |
| Congestion recomputed in `update(t)`, read by `congestion()` | Routing reads one consistent value per tick; `update` can report which roads changed > 20 % so the engine re-routes only when it matters. |
| Signals are a Moore FSM with a held-green override | Simple to test exhaustively; preemption is idempotent (`preempt` is called every tick with the full set). |
| Private `random.Random(seed + 2000)` in traffic | Reproducible runs; traffic randomness can't be disturbed by other modules' draws. |

## One tick (FakeEngine; Ryan's engine follows the same order)

1. advance the clock; 2. `traffic.update(t)` (congestion, jams, signals) → changed roads;
3. new incidents; 4. (smart) mark units whose remaining route uses a changed road;
5. dispatch waiting incidents; 6. (smart) `preempt(corridor_nodes(...))`;
7. move units edge by edge (travel time × speed factor × congestion + signal penalty), re-planning
marked units at the next junction; 8. finish on-scene work and send units home.

## Known limitations

* Road network in this folder is a synthetic 14×14 grid; station data is illustrative.
* The FakeEngine is not a substitute for Ryan's dispatch algorithms (no Hungarian assignment, no A*,
  no ML ETA) and its numbers must not be reported as results.
* The production JS bundle is ~700 kB (Leaflet + Recharts); acceptable for a local demo, could be
  code-split later.
