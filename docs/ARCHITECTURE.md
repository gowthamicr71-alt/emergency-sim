# Architecture

> Living document. Each milestone adds its section.

## Layers

```
 dispatcher machines ──HTTP/WS──►  server/  (FastAPI, auth, REST, WebSocket)
                                      │
                                      ▼
                    core/ DispatchManager  ◄── sim/ SimulationClock thread
                    (queue + unit registry,     (traffic, generator,
                     two locks)                  routing, engine)
                                      │
                                      ▼
                         db/ repository.py ──► PostgreSQL
```

- `core/` — pure domain objects; no networking, no SQL.
- `sim/` — road graph, our own Dijkstra/A*, traffic model, seeded incident generator, clock.
- `db/` — the only place that talks to the database (`repository.py`).
- `server/` — the only place that talks HTTP/WebSocket.

## Concurrency (filled in at M4)

- Lock ordering rule: **always acquire `_queue_lock` before `_units_lock`**.
- No database or routing I/O while holding `_units_lock`.

## Data model (filled in at M5)

## Simulation tick order (filled in at M6)
