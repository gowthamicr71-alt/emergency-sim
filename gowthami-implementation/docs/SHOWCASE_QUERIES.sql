-- Showcase queries (Gowthami), on Ryan's schema (backend/app/db/models.py). Read-only.
-- Run against emergency_sim, or the _test database after the seed.

-- 1. Reference and fleet sizes (should be 3 types / 4 incident types / 9 stations / 18 units)
SELECT (SELECT count(*) FROM unit_type)     AS unit_types,
       (SELECT count(*) FROM incident_type) AS incident_types,
       (SELECT count(*) FROM station)       AS stations,
       (SELECT count(*) FROM unit)          AS units;

-- 2. Incidents not yet resolved, per run (the v_open_incidents view)
SELECT run_id, count(*) AS unresolved_incidents
FROM v_open_incidents
GROUP BY run_id
ORDER BY run_id;

-- 3. Mean response and share within 8 minutes, per strategy, finished runs only.
--    Response = arrived_at - reported_at, both in simulation seconds.
SELECT r.strategy,
       count(*)                                                                    AS answered,
       round(avg((d.arrived_at - i.reported_at) / 60.0)::numeric, 2)               AS mean_response_min,
       round(avg(CASE WHEN (d.arrived_at - i.reported_at) / 60.0 <= 8
                      THEN 1.0 ELSE 0.0 END)::numeric, 3)                          AS share_within_8_min
FROM incident i
JOIN dispatch d ON d.incident_id = i.id
JOIN sim_run r  ON r.id = i.run_id
WHERE r.finished_at IS NOT NULL
GROUP BY r.strategy
ORDER BY r.strategy;

-- 4. Double-booking check, inside each run: no unit has two dispatches whose busy periods overlap.
--    Times restart at 0 in every run, so the comparison must stay within one run (hence the join on run_id).
SELECT ia.run_id, a.unit_id, a.id AS first_dispatch, b.id AS second_dispatch
FROM dispatch a
JOIN dispatch b         ON a.unit_id = b.unit_id AND a.id < b.id
JOIN incident ia        ON ia.id = a.incident_id
JOIN incident ib        ON ib.id = b.incident_id AND ib.run_id = ia.run_id
WHERE b.assigned_at < coalesce(a.completed_at, 'Infinity'::double precision)
  AND a.assigned_at < coalesce(b.completed_at, 'Infinity'::double precision);

-- 5. Run summary: incidents, dispatches, arrivals and completions for every finished run
SELECT r.id AS run_id, r.strategy, r.policy, r.seed, r.sim_hours,
       count(DISTINCT i.id)  AS incidents,
       count(d.id)           AS dispatched,
       count(d.arrived_at)   AS arrived,
       count(d.completed_at) AS completed
FROM sim_run r
LEFT JOIN incident i ON i.run_id = r.id
LEFT JOIN dispatch d ON d.incident_id = i.id
WHERE r.finished_at IS NOT NULL
GROUP BY r.id, r.strategy, r.policy, r.seed, r.sim_hours
ORDER BY r.id;
