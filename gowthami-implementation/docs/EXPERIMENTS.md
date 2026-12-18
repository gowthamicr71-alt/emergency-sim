# Experiments

All results come from the **synthetic development engine** (`FakeEngine`), not the real road network or
Ryan's engine. They describe the simulator, not emergency services in the real world.

## Setup

- Commands: `python scripts/run_headless.py compare --seeds 30 --horizon-s 7200 --rate 6` and `--rate 25`.
- 30 seeds (1–30), two strategies (`naive`, `smart`). Every seed is run under both strategies.
- Incident streams are identical across strategies for each seed. Checked: 30 of 30 seeds match exactly
  on time, type and location.
- Horizon 7200 simulated seconds, then drain until all incidents close.
- Outputs: `backend/data/comparison_summary_rate6.json`, `comparison_summary_rate25.json`, `runs.csv`,
  `trips.csv`, `incidents.csv`.
- Utilisation here is **travel-only**: it counts drive time to the scene, not scene time or the return trip.

## Results at 6 incidents per hour

| Measure | Naive | Smart |
|---|---|---|
| Mean response (min), mean of 30 runs | 2.96 (95 % CI 2.77–3.15) | 2.92 (95 % CI 2.73–3.12) |
| Share answered within 8 min | 1.00 | 1.00 |
| Unanswered incidents | 0 | 0 |
| Travel utilisation | 0.0152 (CI 0.0132–0.0171) | 0.0150 (CI 0.0131–0.0169) |

Paired difference (naive − smart) in mean response: **0.037 min (about 2.2 s)**, 95 % CI 0.025–0.049,
paired t = 6.38, p = 5.7 × 10⁻⁷, n = 30 pairs. Statistically clear on this simulator, but tiny.

## Results at 25 incidents per hour

| Measure | Naive | Smart |
|---|---|---|
| Mean response (min), mean of 30 runs | 4.68 (95 % CI 4.25–5.10) | 4.47 (95 % CI 4.05–4.89) |
| Share answered within 8 min | 0.87 (CI 0.83–0.91) | 0.89 (CI 0.86–0.92) |
| Unanswered incidents | 0 | 0 |
| Travel utilisation | 0.092 (CI 0.084–0.099) | 0.091 (CI 0.082–0.100) |

Paired difference (naive − smart) in mean response: **0.21 min**, 95 % CI −0.25 to 0.67,
paired t = 0.95, p = 0.35, n = 30 pairs.

**Conclusion at 25 per hour: the difference is not statistically significant.** Smart dispatch is not shown
to beat naive dispatch at this load on this simulator. The 6-per-hour result is a real but tiny effect.

## Not yet done

- A database log of these runs. The headless runner does not write to PostgreSQL.
- Any comparison against real emergency data.
- Results on the real road network, once Ryan's engine is in this repository.
