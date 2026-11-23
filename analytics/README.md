# analytics/ (Member 1) — placeholder

Nothing is implemented here yet. Planned later work:

- **Statistics** on stored runs: response-time distributions, Naive vs Smart strategy
  comparison, FCFS vs Priority vs Ageing waiting times (hypothesis tests, confidence intervals).
- **Cloud export** of `incident` / `dispatch` rows to BigQuery, dashboards in Looker.
- **ML ETA model** trained on recorded routes; plugged in through the `eta_predictor`
  hook on `core.strategies.SmartStrategy`.

All reads must go through `db/repository.py`.
