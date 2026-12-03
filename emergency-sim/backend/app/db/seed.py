# backend/app/db/seed.py      run from backend/:  python -m app.db.seed
from sqlalchemy import text
from app.db.session import db_engine
from app.graph.loader import load_graph
from app.graph.road_graph import RoadGraph
from app.sim.fleet import UNIT_FOR_STATION, read_stations

UNIT_TYPES = [("ambulance", 0.75), ("fire_engine", 0.80), ("patrol_car", 0.70)]
INCIDENT_TYPES = [("cardiac", "ambulance", 5), ("accident", "ambulance", 4),
                  ("fire", "fire_engine", 5), ("crime", "patrol_car", 3)]

def main():
    stations = read_stations(RoadGraph(load_graph()))
    with db_engine.begin() as c:
        c.execute(text("TRUNCATE traffic_snapshot, dispatch, incident, sim_run, unit, "
                       "incident_type, unit_type, station RESTART IDENTITY CASCADE"))
        for name, f in UNIT_TYPES:
            c.execute(text("INSERT INTO unit_type(name, avg_speed_factor) VALUES (:n, :f)"),
                      {"n": name, "f": f})
        for name, unit, sev in INCIDENT_TYPES:
            c.execute(text("INSERT INTO incident_type(name, required_unit_type, base_severity) "
                           "SELECT :n, type_id, :s FROM unit_type WHERE name = :u"),
                      {"n": name, "u": unit, "s": sev})
        uid = 0
        for st, units in stations:
            c.execute(text("INSERT INTO station(station_id, name, type, lat, lon, node_id) "
                           "VALUES (:i, :n, :t, :la, :lo, :nd)"),
                      {"i": st.station_id, "n": st.name, "t": st.type,
                       "la": st.lat, "lo": st.lon, "nd": st.node_id})
            for _ in range(units):
                uid += 1
                c.execute(text("INSERT INTO unit(unit_id, type_id, home_station_id, current_node) "
                               "SELECT :u, type_id, :s, :nd FROM unit_type WHERE name = :t"),
                          {"u": uid, "s": st.station_id, "nd": st.node_id,
                           "t": UNIT_FOR_STATION[st.type]})
        # ids were given by hand, so move the SERIAL counters past them
        c.execute(text("SELECT setval('station_station_id_seq', "
                       "(SELECT MAX(station_id) FROM station))"))
        c.execute(text("SELECT setval('unit_unit_id_seq', (SELECT MAX(unit_id) FROM unit))"))
    print(f"seeded {len(stations)} stations and {uid} units")

if __name__ == "__main__":
    main()
