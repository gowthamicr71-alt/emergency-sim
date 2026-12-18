# KPI definitions

Code: `backend/app/analytics/kpis.py`. Tests: `backend/tests/test_kpis.py`.

- **Response time** = arrived_at − reported_at, in minutes. Missing arrival = not counted (never 0).
- **Queue wait** = assigned_at − reported_at, in minutes (time until a unit was sent).
- **Within 8 minutes** = share of answered incidents with response time ≤ 8 min.
- **ETA MAE** = mean |actual_eta_s − predicted_eta_s| over dispatches that have both values, in seconds.
- **Utilisation** (documented definition) = Σ(completed_at − assigned_at) / (units × run length). The
  experiments in `run_headless.py` report **travel-only utilisation** instead: Σ(actual drive time) /
  (units × run length). That excludes scene time and the return trip, so it is lower than the documented
  definition. The trip log does not yet hold completion times, so the documented definition is not
  computed by the headless runner.
- **Summary over runs** = mean, sample standard deviation, and a 95 % t-interval (n − 1 degrees of
  freedom). With fewer than two values the interval is NaN, not zero.
- **Paired comparison** = two strategies on matching seeds (same seed means same incident stream).
  Paired t-test on the per-seed differences. Seeds with a missing value are dropped.

Missing values are dropped and counted; they are never replaced by zero.
