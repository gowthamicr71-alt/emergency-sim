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

- `core/` — pure domain objects; no networking, no SQL, no import of `sim/`.
- `sim/` — road graph, our own Dijkstra/A*, traffic model, seeded incident generator, clock.
- `db/` — the only place that talks to the database (`repository.py`).
- `server/` — the only place that talks HTTP/WebSocket.

## Domain model (M1)

| Abstract class | Concrete classes | What differs (polymorphism) |
|---|---|---|
| `Vehicle` | `Ambulance`, `FireEngine`, `PoliceCar` | `can_handle()`, `speed_factor()` |
| `User` | `Dispatcher`, `Admin` | `role`, `permissions()` |

Every custom exception inherits from `DispatchError`.

| Unit | Incident types it handles |
|---|---|
| Ambulance | MEDICAL, TRAFFIC_ACCIDENT |
| Fire engine | FIRE |
| Police car | CRIME |

### Vehicle state machine

```
          assign()            arrive()            complete()
  IDLE ─────────────► EN_ROUTE ─────────► ON_SCENE ─────────► RETURNING
   ▲                                                              │
   └────────────────────────── arrive() ──────────────────────────┘
```

Only the arrows above are allowed (`ALLOWED_TRANSITIONS` in `core/vehicles.py`).
Anything else raises `InvalidStateTransitionError` and leaves the unit unchanged.

### Design choices

- **Priority order** of incidents: severity (5 first), then earliest report, then lowest id.
- **Ageing:** effective priority = severity + ageing rate × seconds waited.
- **Emergency speed:** 0.75 × normal travel time on the way to an incident; normal
  travel time on the way home (no sirens).
- **Protocols** in `core/vehicles.py` describe what a vehicle needs from a road, route
  and graph, so `core/` does not depend on `sim/`.
- **Closed road:** its travel time is infinite, so a unit waits in front of it.

## Road graph and routing (M2)

- **Adjacency list** (`RoadGraph`): a dictionary from node to the list of roads leaving
  it. Memory O(V + E); listing a node's roads is immediate.
- **Dijkstra and A\*** share one search loop with a `heapq` min-heap. The only difference
  is the estimate of the time left: 0 for Dijkstra, straight-line distance ÷ top speed
  for A\*. The docstring of `astar()` explains why that estimate is admissible.
- **Closed roads** are a frozenset that is replaced, never modified (snapshot swap).
  Readers need no lock; writers use a lock so that no change is lost.
- **Congestion below 1 is rejected**, because it would make the A\* estimate too high.
- **Map loading:** only the largest strongly connected part of the map is kept, so every
  node can reach every other node. The map is saved with an atomic file replace, and the
  area is stored with it, so changing the area downloads a new map.

## Traffic and incidents (M3)

- **Congestion factor** per road, always >= 1: rush hour (default x1.8 from 08:00-10:00
  and 17:00-20:00), random jams (x3-x5 for 10-20 minutes), floods (impassable for a set
  time, then reopen by themselves). A jam and rush hour do not multiply: the slower wins.
- **Closures** are stored only in `RoadGraph`; `TrafficModel.close_edge` passes them on.
  A closure lasts until someone reopens the road.
- **Thread safety:** all traffic data is one frozen snapshot, swapped in under a writer
  lock. Route searches read it without a lock (thousands of reads per search, one write
  per tick).
- **Incident arrivals** are a seeded Poisson process. The rate is higher in rush hour, so
  we use *thinning*: draw exponential gaps at the highest rate and keep each candidate
  with probability rate(t) / highest rate.
- **Repeatability:** one seed is split into two independent streams (arrivals, service
  times). The same seed gives the same incidents whatever the tick length.
- **Service time** on scene is log-normal with a configurable mean per incident type.
- Simulation time 0 is midnight of day 1.

## Concurrency (filled in at M4)

- Lock ordering rule: **always acquire `_queue_lock` before `_units_lock`**.
- No database or routing I/O while holding `_units_lock`.
- Incidents and vehicles contain no locks themselves; the manager's locks protect them.

## Data model (filled in at M5)

## Simulation tick order (filled in at M6)
