# SQL schema

The database follows Ryan's schema (`db/models.py` in his repository, decided 2026-12-05). Our copy of his
models is `backend/app/db/models.py`. The file that creates the database is `backend/app/db/schema.sql`,
which is **generated** by `backend/scripts/make_schema_sql.py` from those models, the reference rows and
`backend/app/db/sql/postgres_objects.sql`. Do not edit `schema.sql` by hand; regenerate it.

`tests/test_db.py::test_orm_matches_the_database` fails if an ORM column is missing from the database.

## Tables (9)

| Table | Holds | Key constraints |
|---|---|---|
| `app_user` | people who log in (password hash only) | unique `username`; role `DISPATCHER` or `ADMIN` |
| `unit_type` | reference: `AMBULANCE`, `FIRE_ENGINE`, `POLICE_CAR` | unique `code` |
| `incident_type` | reference: `MEDICAL`, `TRAFFIC_ACCIDENT`, `FIRE`, `CRIME` | unique `code` |
| `station` | hospitals, fire and police stations | unique `name`; kind `HOSPITAL`/`FIRE`/`POLICE`; lat/lon ranges |
| `unit` | one vehicle, its station, type, status and position | unique `call_sign`; status `IDLE`/`EN_ROUTE`/`ON_SCENE`/`RETURNING` |
| `sim_run` | one simulation run: strategy, policy, length | strategy `NAIVE`/`SMART`; policy `FCFS`/`PRIORITY`/`PRIORITY_AGEING`; `sim_hours > 0` |
| `incident` | one emergency in one run | severity 1–5; status `OPEN`/`DISPATCHED`/`RESOLVED`; lat/lon ranges |
| `dispatch` | one unit sent to one incident | `incident_id` unique (one dispatch per incident); times ordered |
| `request_log` | one HTTP request (no passwords, tokens or bodies) | method and status-code checks |

Foreign keys all use `ON DELETE RESTRICT`, so no row is left pointing at nothing.

## Objects that exist only in PostgreSQL (`app/db/sql/postgres_objects.sql`)

- Index `idx_incident_run (run_id, reported_at)` for the incidents of one run in time order.
- Index `idx_dispatch_unit (unit_id, assigned_at)` for a unit's history.
- Partial unique index `uq_dispatch_one_open_per_unit (unit_id) WHERE completed_at IS NULL`: a unit can have
  only one dispatch that is not completed. This is the database's own guard against double booking.
- View `v_open_incidents`: incidents not `RESOLVED`, with type, unit and assigned time.
- Function `fn_mark_unit_busy` and trigger `trg_mark_unit_busy` on `dispatch`: inserting a dispatch sets the
  unit to `EN_ROUTE` and the incident to `DISPATCHED` in the same transaction.

## Reference rows

`schema.sql` inserts the four incident types and three unit types with fixed ids (1–4 and 1–3), matching
Ryan's migration `0001_initial_schema`. The seed (`app/db/seed.py`) adds stations and units only.

## Building the database

```powershell
psql "$env:DATABASE_URL" -f backend\app\db\schema.sql
```

Run it against a database you own. For destructive tests use `emergency_sim_test` only; the test fixtures
refuse any database whose name does not end in `_test`.
