# COPY of Ryan's file, taken from his guide so Gowthami's code can run.
# Ryan owns it: don't commit your copy; use his version once it is on main.
# backend/app/graph/road_graph.py
import math

R_EARTH_M = 6_371_000

def haversine_m(lat1, lon1, lat2, lon2):
    """Great-circle distance in metres between two (lat, lon) points."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R_EARTH_M * math.asin(math.sqrt(a))

class RoadGraph:
    """Directed weighted graph: adj[u][v] = (length_m, base_s)."""

    def __init__(self, G):
        self.pos = {n: (d["y"], d["x"]) for n, d in G.nodes(data=True)}
        self.adj = {n: {} for n in G.nodes}
        top_kph = 0.0
        for u, v, d in G.edges(data=True):
            if u == v:
                continue                                  # ignore self-loops
            kph = float(d["speed_kph"])
            length = float(d["length"])
            base_s = length / (kph / 3.6)
            top_kph = max(top_kph, kph)
            old = self.adj[u].get(v)
            if old is None or base_s < old[1]:            # keep the faster parallel road
                self.adj[u][v] = (length, base_s)
        self.max_speed_mps = top_kph / 3.6
        self.congestion = lambda u, v, t: 1.0             # Macario's model plugs in here

    def neighbours(self, u):
        for v, (length, base_s) in self.adj[u].items():
            yield v, length, base_s

    def weight(self, u, v, t, factor=0.75):
        """Travel time in seconds right now: base x congestion x unit factor."""
        return self.adj[u][v][1] * self.congestion(u, v, t) * factor

    def nearest_node(self, lat, lon):
        return min(self.pos, key=lambda n: haversine_m(lat, lon, *self.pos[n]))
