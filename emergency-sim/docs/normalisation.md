# Normalisation check (3NF)

**Result:** every table is in third normal form, with one deliberate exception
(`dispatch.run_id`), explained at the end.

The test for each table: every non-key column depends on **the key** (1NF: one value per
cell, no repeating groups), **the whole key** (2NF: no partial dependency; every key here is
a single column, so 2NF holds automatically), and **nothing but the key** (3NF: no non-key
column depends on another non-key column).

| Table | Key | Dependencies | 3NF? |
| --- | --- | --- | --- |
| `station` | station_id | station_id → name, type, lat, lon, node_id | Yes |
| `unit_type` | type_id | type_id → name, avg_speed_factor; name is also unique (a candidate key) | Yes |
| `unit` | unit_id | unit_id → type_id, home_station_id, status, current_node | Yes |
| `incident_type` | itype_id | itype_id → name, required_unit_type, base_severity | Yes |
| `sim_run` | run_id | run_id → strategy, started_at, params | Yes |
| `incident` | incident_id | incident_id → itype_id, run_id, severity, lat, lon, node_id, reported_at, status | Yes |
| `dispatch` | dispatch_id | dispatch_id → incident_id, unit_id, assigned_at, arrived_at, completed_at, predicted_eta_s, actual_eta_s, route_km; also → run_id (see below) | Yes, except run_id |
| `traffic_snapshot` | snap_id | snap_id → run_id, edge_u, edge_v, sim_time, congestion_factor | Yes |

## Where normalising changed the design

- **Unit details live in `unit_type`, not `unit`.** If `unit` stored `type_name` and
  `avg_speed_factor`, then unit_id → type_id → avg_speed_factor would be a transitive
  dependency, and changing an ambulance's speed factor would mean updating every ambulance row.
- **What an incident needs lives in `incident_type`.** `required_unit_type` and
  `base_severity` depend on the type, not on each incident, so they are stored once per type.
  `incident.severity` is still stored per incident because each incident can be one level above
  or below its type's base severity: it really does depend on the incident.
- **Times are not stored twice.** Response time and travel time are worked out in queries
  (`arrived_at - reported_at`), never stored as extra columns that could disagree.
  `actual_eta_s` is the one exception. It is the trip's own measured travel time from the
  engine, which equals `arrived_at - assigned_at`. It is kept because it is the ML target and
  is compared directly with `predicted_eta_s`.

## The deliberate exception: `dispatch.run_id`

`dispatch.run_id` can be found from `dispatch.incident_id → incident.run_id`, so strictly
dispatch_id → incident_id → run_id is a transitive dependency. It is kept on purpose (a
controlled denormalisation) so that the KPI queries and the `idx_dispatch_run (run_id,
assigned_at)` index can filter dispatches by run without joining `incident` first. The risk is
that the two run_ids could disagree. The engine always writes both from the same run, and you
can check it with:

```sql
SELECT COUNT(*) FROM dispatch d JOIN incident i USING (incident_id)
WHERE d.run_id <> i.run_id;          -- should be 0
```
