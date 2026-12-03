-- docs/showcase_queries.sql  (week 6; run in pgAdmin's Query Tool on emergency_sim)

-- 1. JOIN + aggregate: average travel time per unit type
SELECT ut.name, ROUND((AVG(d.actual_eta_s) / 60.0)::numeric, 2) AS avg_minutes
FROM dispatch d
JOIN unit u       ON d.unit_id = u.unit_id
JOIN unit_type ut ON u.type_id = ut.type_id
GROUP BY ut.name;

-- 2. View: open incidents right now
SELECT * FROM v_open_incidents ORDER BY severity DESC, reported_at;

-- 3. Subquery: trips slower than the average
SELECT dispatch_id, actual_eta_s FROM dispatch
WHERE actual_eta_s > (SELECT AVG(actual_eta_s) FROM dispatch);

-- 4. Trigger in action: units currently marked busy
SELECT unit_id, status FROM unit WHERE status <> 'idle';

-- 5. The index at work (look for "Index Scan using idx_dispatch_run")
EXPLAIN ANALYZE SELECT * FROM dispatch WHERE run_id = 1 ORDER BY assigned_at;

-- 6. Strategy comparison (filled in properly in week 9)
SELECT r.strategy, AVG(d.actual_eta_s) AS avg_s,
       PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY d.actual_eta_s) AS p90_s
FROM dispatch d JOIN sim_run r ON d.run_id = r.run_id
GROUP BY r.strategy;

-- 7. Consistency check for the deliberate denormalisation (should return 0)
SELECT COUNT(*) FROM dispatch d JOIN incident i USING (incident_id)
WHERE d.run_id <> i.run_id;
