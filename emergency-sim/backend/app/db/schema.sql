-- backend/app/db/schema.sql   (safe to re-run: drops everything first)
DROP VIEW IF EXISTS v_open_incidents;
DROP TABLE IF EXISTS traffic_snapshot, dispatch, incident, sim_run, unit,
                     incident_type, unit_type, station CASCADE;
DROP FUNCTION IF EXISTS mark_busy() CASCADE;

CREATE TABLE station (
    station_id  SERIAL PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    type        VARCHAR(10)  NOT NULL CHECK (type IN ('hospital', 'fire', 'police')),
    lat         DOUBLE PRECISION NOT NULL,
    lon         DOUBLE PRECISION NOT NULL,
    node_id     BIGINT NOT NULL
);

CREATE TABLE unit_type (
    type_id          SERIAL PRIMARY KEY,
    name             VARCHAR(30) NOT NULL UNIQUE,
    avg_speed_factor NUMERIC(3, 2) NOT NULL CHECK (avg_speed_factor > 0)
);

CREATE TABLE unit (
    unit_id         SERIAL PRIMARY KEY,
    type_id         INT NOT NULL REFERENCES unit_type(type_id),
    home_station_id INT NOT NULL REFERENCES station(station_id),
    status          VARCHAR(10) NOT NULL DEFAULT 'idle'
                    CHECK (status IN ('idle', 'en_route', 'on_scene', 'returning')),
    current_node    BIGINT
);

CREATE TABLE incident_type (
    itype_id           SERIAL PRIMARY KEY,
    name               VARCHAR(30) NOT NULL UNIQUE,
    required_unit_type INT NOT NULL REFERENCES unit_type(type_id),
    base_severity      SMALLINT NOT NULL CHECK (base_severity BETWEEN 1 AND 5)
);

CREATE TABLE sim_run (
    run_id     SERIAL PRIMARY KEY,
    strategy   VARCHAR(10) NOT NULL CHECK (strategy IN ('naive', 'smart')),
    started_at TIMESTAMP NOT NULL DEFAULT now(),
    params     JSONB
);

CREATE TABLE incident (
    incident_id SERIAL PRIMARY KEY,
    itype_id    INT NOT NULL REFERENCES incident_type(itype_id),
    run_id      INT NOT NULL REFERENCES sim_run(run_id) ON DELETE CASCADE,
    severity    SMALLINT NOT NULL CHECK (severity BETWEEN 1 AND 5),
    lat         DOUBLE PRECISION NOT NULL,
    lon         DOUBLE PRECISION NOT NULL,
    node_id     BIGINT NOT NULL,
    reported_at DOUBLE PRECISION NOT NULL,          -- sim seconds
    status      VARCHAR(10) NOT NULL DEFAULT 'waiting'
                CHECK (status IN ('waiting', 'assigned', 'on_scene', 'closed'))
);

CREATE TABLE dispatch (
    dispatch_id     SERIAL PRIMARY KEY,
    incident_id     INT NOT NULL REFERENCES incident(incident_id) ON DELETE CASCADE,
    unit_id         INT NOT NULL REFERENCES unit(unit_id),
    run_id          INT NOT NULL REFERENCES sim_run(run_id) ON DELETE CASCADE,
    assigned_at     DOUBLE PRECISION NOT NULL,      -- sim seconds
    arrived_at      DOUBLE PRECISION,
    completed_at    DOUBLE PRECISION,
    predicted_eta_s DOUBLE PRECISION,
    actual_eta_s    DOUBLE PRECISION,
    route_km        NUMERIC(6, 2),
    CHECK (arrived_at IS NULL OR arrived_at >= assigned_at)
);

CREATE TABLE traffic_snapshot (
    snap_id           BIGSERIAL PRIMARY KEY,
    run_id            INT REFERENCES sim_run(run_id) ON DELETE CASCADE,
    edge_u            BIGINT NOT NULL,
    edge_v            BIGINT NOT NULL,
    sim_time          DOUBLE PRECISION NOT NULL,
    congestion_factor NUMERIC(4, 2) NOT NULL CHECK (congestion_factor >= 1)
);

-- View: live list of open incidents
CREATE VIEW v_open_incidents AS
SELECT i.incident_id, it.name, i.severity, i.reported_at
FROM incident i JOIN incident_type it ON i.itype_id = it.itype_id
WHERE i.status <> 'closed';

-- Trigger: a unit becomes busy as soon as a dispatch row is inserted
CREATE FUNCTION mark_busy() RETURNS trigger AS $$
BEGIN
    UPDATE unit SET status = 'en_route' WHERE unit_id = NEW.unit_id;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_busy AFTER INSERT ON dispatch
FOR EACH ROW EXECUTE FUNCTION mark_busy();

-- Indexes for the KPI queries
CREATE INDEX idx_dispatch_run ON dispatch(run_id, assigned_at);
CREATE INDEX idx_incident_run ON incident(run_id);
