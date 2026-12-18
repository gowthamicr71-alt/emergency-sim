# Incident model

Code: `backend/app/sim/incidents.py`. Tests: `backend/tests/test_incidents.py`.

## Types

| Code | Probability | Required unit | Severity | Mean service time |
|---|---|---|---|---|
| cardiac | 0.30 | ambulance | 4 | 20 min |
| accident | 0.35 | ambulance | 3 | 25 min |
| fire | 0.15 | fire_engine | 4 | 40 min |
| crime | 0.20 | patrol_car | 2 | 15 min |

The probabilities sum to 1 (checked when the module loads).

## Arrival process

Incidents arrive as a Poisson process: gaps between arrivals are exponential with mean
`3600 / rate_per_hour` seconds. `IncidentGenerator(graph, rate_per_hour=6.0, seed=1)` draws
everything from a seeded NumPy generator, so the same seed gives the same incident stream.
Locations are chosen among road junctions, weighted by junction degree.

`due(t)` returns the incidents whose arrival time is at or before `t`, and each incident is returned
once. `make_at(node, type_name, t)` creates a specific incident, for scripted scenarios.

## Service time

Service time is drawn from an exponential distribution with the type's mean. Severity is the type's
base severity plus normal noise (standard deviation 0.7), rounded and clipped to 1–5.

## Validation status

Not validated against real data, which this project does not have. `scripts/validate_incidents.py` runs a
Kolmogorov–Smirnov test on 5000 draws per distribution, seed 11 for gaps and a separate stream for service
times. Results in `backend/data/incident_validation.json`:

- Arrival gaps vs Exponential(600 s): D = 0.011, p = 0.62.
- Cardiac service vs Exponential(1200 s): D = 0.013, p = 0.34.
- Accident service vs Exponential(1500 s): D = 0.017, p = 0.10.
- Fire service vs Exponential(2400 s): D = 0.013, p = 0.36.
- Crime service vs Exponential(900 s): D = 0.017, p = 0.11.

All are consistent with their targets at α = 0.05. This shows the implementation matches the stated model.
It does not show the model matches real emergencies. The incident mix matches the brief by construction, and
the unit tests check that.

Note: the incidents in the synthetic dataset come from the fake engine's own spawner, not from this
generator. So `trips.csv` does not use this model directly.
