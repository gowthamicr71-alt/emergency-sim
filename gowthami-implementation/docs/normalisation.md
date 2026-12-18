# Normalisation

Target: third normal form (3NF) for the reference and run tables. The schema is Ryan's `db/models.py`,
which states the same target in its module docstring.

- **Reference data is stored once.** `unit_type` and `incident_type` hold one name per code. `station`
  and `unit` hold one fact per key. Units and incidents refer to types by id, so a type name is never
  repeated on every row.
- **Run data is keyed by run.** `incident` carries `run_id`, and every incident belongs to exactly one run.
- **A dispatch does not repeat its run.** `dispatch` refers to `incident_id`, and the run follows from the
  incident. This is why `dispatch` has no `run_id` column. The KPI queries that need the run join through
  `incident`. The one-dispatch-per-incident rule (unique `incident_id`) keeps this link single-valued.
- **Derived values are not stored.** Response time, queue wait and utilisation are computed from the
  timestamps (`app/analytics/kpis.py` for the Python side, the showcase queries for SQL). Only the raw
  times are kept.

Deliberate exceptions:

- `incident.lat` and `incident.lon` repeat the node position. They let the map read a point without a join
  to the road graph, which the database does not contain.
- `unit.current_node` and `incident.node_id` are kept as plain numbers for the same reason: the road graph is
  not in the database, so node ids cannot be checked by a foreign key.
- `request_log` is a flat log by design. Its rows are never updated and do not need keys beyond the id.
