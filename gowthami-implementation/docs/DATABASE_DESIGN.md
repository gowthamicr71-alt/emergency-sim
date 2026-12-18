# Database design (Gowthami)

PostgreSQL 16, SQLAlchemy 2.x. The schema is **Ryan's** (`db/models.py`, team decision 2026-12-05).
Our copy is `backend/app/db/models.py`, marked as a copy. `backend/app/db/schema.sql` is generated from
those models by `backend/scripts/make_schema_sql.py`, together with the reference rows and
`backend/app/db/sql/postgres_objects.sql`. `tests/test_db.py` runs the seed, the lifecycle and the integrity
checks against a real database.

## Tables

| Table | Purpose |
|---|---|
| `app_user` | People who log in. Only a password hash is stored. Role `DISPATCHER` or `ADMIN`. |
| `unit_type` | Reference: `AMBULANCE`, `FIRE_ENGINE`, `POLICE_CAR` (ids 1–3). |
| `incident_type` | Reference: `MEDICAL`, `TRAFFIC_ACCIDENT`, `FIRE`, `CRIME` (ids 1–4). |
| `station` | Hospitals, fire and police stations, from `data/stations.csv` (nine in the default layout). |
| `unit` | One vehicle: call sign, type, home station, status (`IDLE`, `EN_ROUTE`, `ON_SCENE`, `RETURNING`), current node. |
| `sim_run` | One simulation run: seed, strategy (`NAIVE`/`SMART`), policy (`FCFS`/`PRIORITY`/`PRIORITY_AGEING`), `sim_hours`, start and finish times. |
| `incident` | One emergency inside one run: type, severity 1–5, node, position, reported time (simulation seconds), status. |
| `dispatch` | One unit sent to one incident: assigned, arrived and completed times (simulation seconds) and the predicted route time. |
| `request_log` | One HTTP request: method, endpoint, status code, time taken, client address. No bodies, passwords or tokens. |

There is no traffic table and no load (arrival rate) column in `sim_run`. The load comparison (6 and 25
incidents per hour) is kept in the CSV outputs of `scripts/run_headless.py`, not in the database.

The view `v_open_incidents` lists the incidents that are not `RESOLVED`, with their type, run, unit and
assigned time.

## Integrity rules

Rules the database enforces itself, whatever the application does:

- **Foreign keys** all use `ON DELETE RESTRICT`. A row still in use cannot be deleted.
- **CHECK constraints** on allowed values (codes, statuses, strategy, policy), ranges (severity, latitude,
  longitude, status code) and time order (`arrived_at >= assigned_at`, `completed_at >= arrived_at`).
- **One dispatch per incident.** `dispatch.incident_id` is unique.
- **One open dispatch per unit.** The partial unique index `uq_dispatch_one_open_per_unit` covers the
  rows where `completed_at IS NULL`. A unit cannot be sent to a second incident until its first dispatch
  is completed.
- **Trigger** `trg_mark_unit_busy` (function `fn_mark_unit_busy`) runs after each dispatch insert. In the
  same transaction it sets the unit to `EN_ROUTE` and the incident to `DISPATCHED`.

The application layer (`app/db/crud.py`) turns an `IntegrityError` from the double-booking index into
`DispatchRejected`. The test `test_raw_sql_double_booking_is_refused_by_the_database` bypasses the
application and shows the database refusing the same mistake, so the rule does not depend on the
application code.

## Indexes

- `idx_incident_run (run_id, reported_at)`: the incidents of one run in time order.
- `idx_dispatch_unit (unit_id, assigned_at)`: one unit's history.
- `uq_dispatch_one_open_per_unit (unit_id) WHERE completed_at IS NULL`: the open-dispatch guard above.

## Normalisation

See `normalisation.md`. In short: reference data is stored once and referred to by id, run data is keyed by
`run_id`, and derived values (response time, utilisation) are computed from the stored timestamps.

## Migrations and safety

- No `DROP` or `TRUNCATE` runs at startup or during seeding.
- Schema changes come from Ryan's models and migrations: his `models.py` is changed in his repository, copied
  here, and `schema.sql` is regenerated. An applied migration is never edited.
- The seed is idempotent (`INSERT ... ON CONFLICT DO NOTHING`). It never deletes, so experiment data
  survives a re-seed. If a stored reference row differs from the data, it raises `SeedMismatch` instead of
  overwriting it.
- Destructive test setup only runs against a database whose name ends in `_test`
  (`destructive_test_url()` in `app/db/session.py`). It refuses `emergency_sim`.
- Credentials come from environment variables (see `backend/.env.example`). None are stored in code.
