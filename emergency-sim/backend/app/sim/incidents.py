# backend/app/sim/incidents.py
import numpy as np
from app.sim.entities import Incident

# name: (probability, unit needed, base severity)
INCIDENT_TYPES = {
    "cardiac":  (0.30, "ambulance",   5),
    "accident": (0.35, "ambulance",   4),
    "fire":     (0.15, "fire_engine", 5),
    "crime":    (0.20, "patrol_car",  3),
}
MEAN_SERVICE_MIN = {"cardiac": 20, "accident": 25, "fire": 40, "crime": 15}

class IncidentGenerator:
    def __init__(self, graph, rate_per_hour=6.0, seed=1):
        self.graph = graph
        self.rate = rate_per_hour / 3600.0                 # lambda per sim second
        self.rng = np.random.default_rng(seed)
        self.nodes = list(graph.pos)
        # busier junctions (more roads leaving them) get more incidents
        w = np.array([len(graph.adj[n]) for n in self.nodes], dtype=float)
        self.weights = w / w.sum()
        self.names = list(INCIDENT_TYPES)
        self.probs = [INCIDENT_TYPES[n][0] for n in self.names]
        self.counter = 0
        self.next_time = None

    def due(self, t):
        """All incidents whose arrival time is <= t, in time order."""
        if self.next_time is None:                         # first call: start the clock here
            self.next_time = t + float(self.rng.exponential(1 / self.rate))
        out = []
        while self.next_time <= t:
            out.append(self._random_incident(self.next_time))
            self.next_time += float(self.rng.exponential(1 / self.rate))
        return out

    def _random_incident(self, t):
        name = str(self.rng.choice(self.names, p=self.probs))
        node = self.nodes[self.rng.choice(len(self.nodes), p=self.weights)]
        base = INCIDENT_TYPES[name][2]
        severity = int(np.clip(base + self.rng.integers(-1, 2), 1, 5))   # base -1, 0 or +1
        return self.make_at(node, name, t, severity)

    def make_at(self, node, type_name, t, severity=None):
        """Also used for incidents the dispatcher adds by clicking the map."""
        _, unit, base = INCIDENT_TYPES[type_name]
        self.counter += 1
        lat, lon = self.graph.pos[node]
        sev = base if severity is None else int(severity)
        return Incident(self.counter, type_name, unit, sev, node, lat, lon, t)

def service_time(type_name, rng):
    """Seconds spent on scene: exponential with a mean per incident type."""
    return float(rng.exponential(MEAN_SERVICE_MIN[type_name] * 60))
