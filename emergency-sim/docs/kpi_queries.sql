-- docs/kpi_queries.sql  (week 9)

-- the query behind kpis_by_strategy(): one row per strategy, finished runs only
SELECT r.strategy,
       COUNT(*) AS trips,
       ROUND((AVG(d.arrived_at - i.reported_at) / 60)::numeric, 2)        AS avg_response_min,
       ROUND((PERCENTILE_CONT(0.9) WITHIN GROUP
              (ORDER BY d.arrived_at - i.reported_at) / 60)::numeric, 2)   AS p90_response_min,
       ROUND(100.0 * AVG(CASE WHEN d.arrived_at - i.reported_at <= 480
                              THEN 1 ELSE 0 END), 1)                       AS pct_within_8_min,
       ROUND(AVG(d.assigned_at - i.reported_at)::numeric, 1)               AS avg_queue_wait_s,
       ROUND(AVG(ABS(d.predicted_eta_s - d.actual_eta_s))::numeric, 1)     AS eta_mae_s
FROM dispatch d
JOIN incident i ON i.incident_id = d.incident_id
JOIN sim_run r  ON r.run_id = d.run_id
WHERE d.arrived_at IS NOT NULL
  AND r.params ->> 'finished' = 'true'
GROUP BY r.strategy
ORDER BY r.strategy;

-- Unit utilisation per finished run. Counts dispatch -> leaving the scene; the drive home
-- is not included, so call it an approximation in the report.
SELECT r.run_id, r.strategy,
       ROUND(100.0 * SUM(d.completed_at - d.assigned_at)::numeric
             / ((SELECT COUNT(*) FROM unit)
                * (MAX(d.completed_at) - MIN(d.assigned_at)))::numeric, 1) AS utilisation_pct
FROM dispatch d JOIN sim_run r ON r.run_id = d.run_id
WHERE d.completed_at IS NOT NULL AND r.params ->> 'finished' = 'true'
GROUP BY r.run_id, r.strategy;
