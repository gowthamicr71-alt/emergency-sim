# city_wide_head: the experiment matrix rerun on the canonical engine

- **Engine:** Ryan's engine at `C:\dispatch\ryan-engine`, an unmodified `git archive` of commit 980e6d6 (`ryan-engine-head`, the canonical engine). See `provenance.json` (`ryan_repo_name`, `ryan_source_note`).
- **Matrix:** 8 seeds × rates 6 and 25 per hour × naive and smart, 8 simulated hours each, so 32 runs and 3,286 trips. Run with `scripts/run_real_engine.py --seeds 8 --rates 6 25 --hours 8`, finished 2026-12-18 00:50, with network access blocked.
- **Compared with `data/city_wide`** (the same matrix from the archive engine, kept unchanged): all 32 rows of `runs.csv` and all 3,286 lines of `trips.csv` are identical. For these runs, the two engine copies give the same results.
- **Derived here:**
  - `kpis.json`, from `scripts/real_engine_kpis.py`.
  - `utilisation_full_cycle_rate6.json` and `utilisation_full_cycle_rate25.json`, from `scripts/utilisation_full_cycle.py --seeds 8 --hours 8`.
  - The ETA model and metrics in `models/city_wide_head/`, from `app/ml/train_eta.py`.
- **Rates:** rate 6 is the operational scenario. Rate 25 is an **overload** stress test: those runs did not drain, and their response times cover answered incidents only. Report the two rates separately.
