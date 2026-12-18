-- PostgreSQL-only objects, applied by migration 0001 after the tables exist.

-- Incidents of one run in time order (KPIs, statistics, replay).
CREATE INDEX idx_incident_run ON incident (run_id, reported_at);

-- A unit's dispatches in time order (unit history, utilisation).
CREATE INDEX idx_dispatch_unit ON dispatch (unit_id, assigned_at);

-- A unit may have at most ONE open dispatch (not yet completed). This is a
-- partial unique index: it only covers rows matching the WHERE clause. It is
-- the database's own guard against assigning one unit to two incidents.
CREATE UNIQUE INDEX uq_dispatch_one_open_per_unit
    ON dispatch (unit_id)
    WHERE completed_at IS NULL;

-- Every incident that is not resolved yet, with its type, run and the unit
-- sent to it (if any). LEFT JOIN keeps incidents that have no dispatch yet.
CREATE VIEW v_open_incidents AS
SELECT
    i.id,
    i.run_id,
    it.code AS incident_type,
    i.severity,
    i.node_id,
    i.lat,
    i.lon,
    i.reported_at,
    i.status,
    u.call_sign AS unit_call_sign,
    d.assigned_at
FROM incident AS i
JOIN incident_type AS it ON it.id = i.incident_type_id
LEFT JOIN dispatch AS d ON d.incident_id = i.id
LEFT JOIN unit AS u ON u.id = d.unit_id
WHERE i.status <> 'RESOLVED';

-- When a dispatch row is inserted, mark its unit busy and its incident
-- dispatched, in the same transaction as the insert.
CREATE FUNCTION fn_mark_unit_busy() RETURNS trigger AS $$
BEGIN
    UPDATE unit SET status = 'EN_ROUTE' WHERE id = NEW.unit_id;
    UPDATE incident SET status = 'DISPATCHED' WHERE id = NEW.incident_id;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_mark_unit_busy
    AFTER INSERT ON dispatch
    FOR EACH ROW
    EXECUTE FUNCTION fn_mark_unit_busy();
