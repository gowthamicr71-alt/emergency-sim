# backend/tests/test_incidents.py
import numpy as np
import pytest
from app.graph.loader import load_graph
from app.graph.road_graph import RoadGraph
from app.sim.incidents import IncidentGenerator, service_time

@pytest.fixture(scope="module")
def graph():
    return RoadGraph(load_graph())

def test_same_seed_same_incidents(graph):
    a = IncidentGenerator(graph, 6, seed=3); b = IncidentGenerator(graph, 6, seed=3)
    a.due(0); b.due(0)
    ia, ib = a.due(10 * 3600), b.due(10 * 3600)
    assert [(i.reported_at, i.node_id, i.type_name) for i in ia] == \
           [(i.reported_at, i.node_id, i.type_name) for i in ib]

def test_rate_is_about_right(graph):
    g = IncidentGenerator(graph, 6, seed=1); g.due(0)
    n = len(g.due(500 * 3600))
    assert 2700 < n < 3300                     # 6/h x 500 h = 3000

def test_severity_and_unit_are_valid(graph):
    g = IncidentGenerator(graph, 6, seed=2); g.due(0)
    for i in g.due(50 * 3600):
        assert 1 <= i.severity <= 5
        assert i.required_unit_type in {"ambulance", "fire_engine", "patrol_car"}

def test_service_time_positive():
    rng = np.random.default_rng(0)
    assert all(service_time("fire", rng) > 0 for _ in range(100))
