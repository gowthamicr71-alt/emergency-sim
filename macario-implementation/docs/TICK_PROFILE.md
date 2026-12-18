# Tick outlier and memory: measured

Status: **measured** (two runs, one machine, same settings). Source: `docs/benchmarks/tick_profile.json` (the second
run, which also records memory), produced by `backend/scripts/profile_ticks.py`. The first run, before memory
sampling was added, gave the same pattern: four ticks with route searches, 29 searches, max tick 6.4 s.

## Setup

- Engine: Ryan's `SimulationEngine` on the Bengaluru OSM road graph, ALT router (`RouterWithFallback`).
- Strategy `smart`, seed 1, rate 6 incidents per simulated hour, one simulated hour, tick `dt` = 1 s (3,600 ticks).
- Each tick is timed. Route searches (the router's `__call__`) and garbage-collection pauses inside a tick are
  timed separately. Process memory (RSS) is sampled after each tick.
- Engine build (not in the tick numbers): 54.7 s in this run (69.0 s in the first run).

## Tick timing

| Measure | Value |
|---|---|
| Ticks | 3,600 |
| Tick time, mean / median / p99 / max | 3.04 ms / 0.20 ms / 0.44 ms / **6,261 ms** |
| Ticks that ran at least one route search | 4 of 3,600 |
| Route searches in the hour | 29 (mean 349 ms each) |
| Mean tick time with a search / without | 2,549 ms / 0.21 ms |
| Time in route searches | 10,115 ms of about 10,933 ms total tick time (about 92.5%) |
| Time in garbage collection | 13.4 ms in total |

Slowest ticks (this run):

| Tick | Tick time | Route searches | Time in searches | GC |
|---|---|---|---|---|
| 2985 | 6,261 ms | 8 | 6,241 ms | 3.6 ms |
| 2423 | 2,131 ms | 7 | 2,111 ms | 0.0 ms |
| 1645 | 1,608 ms | 9 | 1,586 ms | 0.3 ms |
| 2850 | 194 ms | 5 | 176 ms | 0.0 ms |

## Interpretation

- The outlier is route search, not the tick loop and not garbage collection. Garbage collection is under 0.2% of
  the time. Ticks without a search take about 0.2 ms.
- Searches happen at dispatch time. A tick that dispatches several candidate units runs several searches back to
  back. Each search takes roughly 0.2 to 1.0 s on the city graph. This matches the earlier note that the smart
  strategy searches per candidate unit. The searches are not cached across ticks.
- The earlier benchmark (2.21 s tick, 408 ms snapshot) came from a different scenario and is not directly
  comparable with this run.

## Memory

| Point | Process RSS |
|---|---|
| After engine build (graph, ALT index, engine) | 1,463.8 MB |
| Peak during the one-hour run | 1,464.6 MB |
| End of run | 1,464.6 MB |

- These figures are for the profiling process only (Ryan's engine and the shared road graph loaded by the adapter).
  They do not include the uvicorn server, the browser or the database.
- The earlier note of a 3.5 GB peak was not reproduced here and is not used in this document. Its source was not
  recorded, so it stays unverified.
- Memory did not grow during the run in this scenario. The large figure is the graph load.

## Consequences and what is not done

- A 6.3 s tick is a real stall in the live view. The tick, and so the live update, waits for the searches to finish.
  The page can freeze briefly at each busy dispatch. This is measured, not yet fixed.
- Not done: reducing the search cost (for example caching per origin, destination and traffic signature, or limiting
  the candidate count). Any change must be re-measured with `profile_ticks.py` before it is claimed.
- One seed and the smart strategy only. The naive strategy and other seeds were not profiled in this document.
