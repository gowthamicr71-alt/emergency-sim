"""Tests for sim/road_graph.py."""

import math
from dataclasses import FrozenInstanceError, replace
from typing import Any

import pytest

from core.geo import haversine_m
from core.incident import Incident, IncidentType
from core.vehicles import Ambulance, EdgeLike
from sim.road_graph import Edge, RoadGraph
from tests.fixtures.graphs import diamond


class EvenTraffic:
    """Slows every road by the same factor."""

    def __init__(self, factor: float) -> None:
        self.factor = factor

    def congestion_factor(self, edge: EdgeLike) -> float:
        return self.factor


def edge_1_to_2() -> Edge:
    return diamond().edges[0]


# ------------------------------------------------------------ distance


def test_haversine_of_one_degree_of_latitude() -> None:
    # 2 * pi * 6,371,000 m / 360 = 111,194.93 m
    assert haversine_m(12.0, 77.0, 13.0, 77.0) == pytest.approx(111_194.93, abs=0.01)


def test_one_degree_of_longitude_shrinks_away_from_the_equator() -> None:
    # 111,194.93 m * cos(60 degrees) = about 55,597 m (the arc is slightly shorter)
    assert haversine_m(60.0, 10.0, 60.0, 11.0) == pytest.approx(55_597, abs=3)


def test_haversine_of_a_point_to_itself_is_zero() -> None:
    assert haversine_m(12.9, 77.4, 12.9, 77.4) == 0.0


# ------------------------------------------------------------ building the graph


def test_edge_cannot_be_changed() -> None:
    with pytest.raises(FrozenInstanceError):
        edge_1_to_2().base_time_s = 1.0  # type: ignore[misc]  # proves it is frozen


def test_neighbours_lists_outgoing_edges_only() -> None:
    graph = diamond().to_road_graph()
    assert [(e.u, e.v) for e in graph.neighbours(1)] == [(1, 2), (1, 3)]
    assert graph.neighbours(4) == []
    assert graph.neighbours(5) == []


def test_changing_the_returned_list_does_not_change_the_graph() -> None:
    graph = diamond().to_road_graph()
    graph.neighbours(1).clear()
    assert len(graph.neighbours(1)) == 2


def test_parallel_roads_are_both_kept() -> None:
    graph = diamond().to_road_graph()
    graph.add_edge(replace(edge_1_to_2(), key=1))
    assert [(e.v, e.key) for e in graph.neighbours(1)] == [(2, 0), (3, 0), (2, 1)]


def test_unknown_node_has_no_neighbours() -> None:
    with pytest.raises(ValueError, match="99"):
        diamond().to_road_graph().neighbours(99)


@pytest.mark.parametrize(
    "changes",
    [
        {"u": 99},
        {"v": 99},
        {"base_time_s": 0.0},
        {"base_time_s": -1.0},
        {"base_time_s": math.inf},
        {"base_time_s": math.nan},
        {"length_m": -1.0},
        {"length_m": math.nan},
        {"length_m": math.inf},
    ],
)
def test_bad_edge_is_rejected(changes: dict[str, Any]) -> None:
    graph = diamond().to_road_graph()
    with pytest.raises(ValueError, match="edge"):
        graph.add_edge(replace(edge_1_to_2(), key=1, **changes))


def test_same_edge_cannot_be_added_twice() -> None:
    graph = diamond().to_road_graph()
    with pytest.raises(ValueError, match="already"):
        graph.add_edge(edge_1_to_2())


def test_same_node_cannot_be_added_twice() -> None:
    graph = diamond().to_road_graph()
    with pytest.raises(ValueError, match="already"):
        graph.add_node(1, 12.0, 77.0)


def test_lists_of_nodes_and_edges_have_a_fixed_order() -> None:
    """Nodes in the order added; edges grouped by start node, then in the order added."""
    graph = diamond().to_road_graph()
    assert graph.node_ids() == [1, 2, 3, 4, 5]
    assert graph.edge_ids() == [(1, 2, 0), (1, 3, 0), (2, 4, 0), (3, 4, 0)]


def test_edge_ids_include_closed_roads() -> None:
    graph = diamond().to_road_graph()
    graph.close_edge(1, 2)
    assert (1, 2, 0) in graph.edge_ids()


def test_position_and_has_edge() -> None:
    graph = diamond().to_road_graph()
    assert graph.position(2) == (12.901, 77.481)
    assert graph.has_edge(1, 2, 0)
    assert not graph.has_edge(2, 1, 0)
    assert not graph.has_edge(1, 2, 1)
    with pytest.raises(ValueError, match="99"):
        graph.position(99)


# ------------------------------------------------------------ nearest node


def test_nearest_node() -> None:
    graph = diamond().to_road_graph()
    assert graph.nearest_node(12.9009, 77.4811) == 2
    assert graph.nearest_node(13.0, 77.6) == 5


def test_nearest_node_of_an_empty_graph_is_an_error() -> None:
    with pytest.raises(ValueError, match="empty"):
        RoadGraph().nearest_node(12.9, 77.4)


# ------------------------------------------------------------ travel time


def test_edge_time_without_traffic_is_the_base_time() -> None:
    assert diamond().to_road_graph().edge_time(edge_1_to_2()) == 30.0


def test_edge_time_is_multiplied_by_congestion() -> None:
    graph = diamond().to_road_graph()
    assert graph.edge_time(edge_1_to_2(), EvenTraffic(2.5)) == 75.0


@pytest.mark.parametrize("bad_factor", [0.99, 0.0, -1.0, math.nan])
def test_congestion_below_one_is_rejected(bad_factor: float) -> None:
    """A factor below 1 would break the A* heuristic."""
    graph = diamond().to_road_graph()
    with pytest.raises(ValueError, match="congestion"):
        graph.edge_time(edge_1_to_2(), EvenTraffic(bad_factor))


def test_max_speed_is_the_fastest_road() -> None:
    graph = RoadGraph()
    graph.add_node(1, 12.900, 77.480)
    graph.add_node(2, 12.901, 77.480)
    assert graph.max_speed_m_per_s == 0.0
    graph.add_edge(Edge(1, 2, 0, 200.0, 20.0, 12.900, 77.480, 12.901, 77.480))
    graph.add_edge(Edge(1, 2, 1, 300.0, 10.0, 12.900, 77.480, 12.901, 77.480))
    graph.add_edge(Edge(2, 1, 0, 200.0, 40.0, 12.901, 77.480, 12.900, 77.480))
    assert graph.max_speed_m_per_s == 30.0


def test_max_speed_never_trusts_a_length_shorter_than_the_straight_line() -> None:
    """Rounded map data may be too short; the A* heuristic must stay safe."""
    graph = RoadGraph()
    graph.add_node(1, 12.900, 77.480)
    graph.add_node(2, 12.901, 77.480)  # 111.19 m away
    graph.add_edge(Edge(1, 2, 0, 50.0, 10.0, 12.900, 77.480, 12.901, 77.480))
    assert graph.max_speed_m_per_s == pytest.approx(11.119, abs=0.001)


# ------------------------------------------------------------ closing roads


def test_closed_edge_disappears_until_it_is_reopened() -> None:
    graph = diamond().to_road_graph()
    graph.close_edge(1, 2)
    assert [e.v for e in graph.neighbours(1)] == [3]
    assert graph.edge_time(edge_1_to_2()) == math.inf
    graph.reopen_edge(1, 2)
    assert [e.v for e in graph.neighbours(1)] == [2, 3]
    assert graph.edge_time(edge_1_to_2()) == 30.0


def test_closing_one_parallel_road_leaves_the_other_open() -> None:
    graph = diamond().to_road_graph()
    graph.add_edge(replace(edge_1_to_2(), key=1))
    graph.close_edge(1, 2, key=1)
    assert [(e.v, e.key) for e in graph.neighbours(1)] == [(2, 0), (3, 0)]


def test_roads_are_closed_and_reopened_independently() -> None:
    graph = diamond().to_road_graph()
    graph.close_edge(1, 2)
    graph.close_edge(1, 3)
    assert graph.neighbours(1) == []
    graph.reopen_edge(1, 3)
    assert [e.v for e in graph.neighbours(1)] == [3]


def test_closing_twice_then_reopening_once_opens_the_road() -> None:
    graph = diamond().to_road_graph()
    graph.close_edge(1, 2)
    graph.close_edge(1, 2)
    graph.reopen_edge(1, 2)
    assert graph.edge_time(edge_1_to_2()) == 30.0


def test_closing_or_reopening_an_unknown_edge_is_an_error() -> None:
    graph = diamond().to_road_graph()
    with pytest.raises(ValueError, match="no edge"):
        graph.close_edge(4, 1)
    with pytest.raises(ValueError, match="no edge"):
        graph.reopen_edge(4, 1)


# ------------------------------------------------------------ with a real vehicle


def test_vehicle_drives_on_the_real_graph_and_waits_at_a_closed_road() -> None:
    network = diamond()
    graph = network.to_road_graph()

    class RouteViaTwo:
        edges = network.edges[:2]

    unit = Ambulance(unit_id=1, current_node=1, home_station_id=1)
    unit.assign(
        Incident(
            id=1,
            type=IncidentType.MEDICAL,
            severity=3,
            node_id=4,
            lat=12.9,
            lon=77.482,
            reported_at=0.0,
        ),
        RouteViaTwo(),
    )
    graph.close_edge(2, 4)
    assert unit.advance(1000.0, graph) is False
    assert unit.current_node == 2
    graph.reopen_edge(2, 4)
    assert unit.advance(22.5, graph) is True  # 30 s * 0.75
