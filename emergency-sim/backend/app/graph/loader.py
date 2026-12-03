# COPY of Ryan's file, taken from his guide so Gowthami's code can run.
# Ryan owns it: don't commit your copy; use his version once it is on main.
# backend/app/graph/loader.py
import networkx as nx
import osmnx as ox
from app.config import AREA_CENTER, AREA_DIST_M, DATA_DIR

GRAPH_FILE = DATA_DIR / "area.graphml"
CITY_SPEEDS_KPH = {"motorway": 80, "trunk": 60, "primary": 40, "secondary": 35,
                   "tertiary": 30, "unclassified": 25, "residential": 20}

def load_graph(force=False):
    """Download the drivable road network once, then reuse the cached file."""
    if GRAPH_FILE.exists() and not force:
        return ox.load_graphml(GRAPH_FILE)
    G = ox.graph_from_point(AREA_CENTER, dist=AREA_DIST_M, network_type="drive")
    G = ox.routing.add_edge_speeds(G, hwy_speeds=CITY_SPEEDS_KPH, fallback=25)
    G = ox.routing.add_edge_travel_times(G)
    biggest = max(nx.strongly_connected_components(G), key=len)
    G = G.subgraph(biggest).copy()
    DATA_DIR.mkdir(exist_ok=True)
    ox.save_graphml(G, GRAPH_FILE)
    return G
