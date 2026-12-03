# backend/app/sim/fleet.py
import csv
from app.config import DATA_DIR
from app.sim.entities import Station, make_vehicle

UNIT_FOR_STATION = {"hospital": "ambulance", "fire": "fire_engine", "police": "patrol_car"}

def read_stations(graph):
    """(Station, number_of_units) for every row of data/stations.csv, in file order."""
    out = []
    with open(DATA_DIR / "stations.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            lat, lon = float(row["lat"]), float(row["lon"])
            st = Station(int(row["station_id"]), row["name"], row["type"], lat, lon,
                         graph.nearest_node(lat, lon))
            out.append((st, int(row["units"])))
    return out

def load_fleet(graph):
    """Stations and vehicles; unit ids are 1, 2, 3 ... in file order (same as seed.py)."""
    stations, vehicles, uid = [], [], 0
    for st, units in read_stations(graph):
        stations.append(st)
        for _ in range(units):
            uid += 1
            vehicles.append(make_vehicle(UNIT_FOR_STATION[st.type], uid, st.node_id))
    return stations, vehicles
