"""Tests for sim/loader.py. Any attempt to use the network fails the test."""

import math
import socket
from pathlib import Path
from typing import Any

import networkx as nx
import osmnx as ox
import pytest

from sim import loader
from sim.loader import KENGERI, Area, BoundingBox, load_road_graph
from sim.routing import astar


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("a test tried to use the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)


def osm_like_graph() -> nx.MultiDiGraph:
    """Build a graph shaped like an osmnx download.

    1 <-> 2 <-> 3 is usable. Node 4 can be entered but never left, and node 2
    has a road that only leads back to itself.
    """
    graph = nx.MultiDiGraph(crs="epsg:4326")
    for node, (lat, lon) in {
        1: (12.900, 77.480),
        2: (12.905, 77.480),
        3: (12.910, 77.480),
        4: (12.915, 77.480),
    }.items():
        graph.add_node(node, y=lat, x=lon)
    road: dict[str, Any] = {"osmid": 1, "highway": "residential", "length": 1000.0}
    for u, v in [(1, 2), (2, 1), (2, 3), (3, 2), (3, 4), (2, 2)]:
        graph.add_edge(u, v, **road, maxspeed="36")
    return graph


class FakeDownload:
    """Stands in for OpenStreetMap and counts how often it is asked."""

    def __init__(self) -> None:
        self.areas: list[Area] = []

    def __call__(self, area: Area) -> nx.MultiDiGraph:
        self.areas.append(area)
        return osm_like_graph()


def cached_files(data_dir: Path) -> list[str]:
    return sorted(p.relative_to(data_dir).as_posix() for p in data_dir.rglob("*") if p.is_file())


# ------------------------------------------------------------ conversion


def test_travel_time_comes_from_length_and_speed_limit(tmp_path: Path) -> None:
    graph = load_road_graph(KENGERI, data_dir=tmp_path, download=FakeDownload())
    (edge,) = graph.neighbours(1)
    assert (edge.u, edge.v, edge.length_m) == (1, 2, 1000.0)
    assert edge.base_time_s == pytest.approx(100.0)  # 1000 m at 36 km/h = 10 m/s
    assert (edge.u_lat, edge.u_lon, edge.v_lat, edge.v_lon) == (12.900, 77.480, 12.905, 77.480)


def test_node_positions_are_not_swapped(tmp_path: Path) -> None:
    graph = load_road_graph(KENGERI, data_dir=tmp_path, download=FakeDownload())
    # 0.005 degrees of latitude = 111,194.93 m * 0.005 = 555.97 m. If latitude and
    # longitude were swapped, the same step would be only about 120 m.
    assert graph.straight_line_m(1, 2) == pytest.approx(555.97, abs=0.01)
    assert graph.nearest_node(12.9099, 77.480) == 3


def test_dead_ends_that_cannot_be_left_are_removed(tmp_path: Path) -> None:
    graph = load_road_graph(KENGERI, data_dir=tmp_path, download=FakeDownload())
    assert not graph.has_node(4)
    for src in (1, 2, 3):
        for dst in (1, 2, 3):
            assert astar(graph, src, dst).nodes[-1] == dst


def test_roads_that_lead_back_to_themselves_are_removed(tmp_path: Path) -> None:
    graph = load_road_graph(KENGERI, data_dir=tmp_path, download=FakeDownload())
    assert sorted(e.v for e in graph.neighbours(2)) == [1, 3]


# ------------------------------------------------------------ cache


def test_second_load_uses_the_cache(tmp_path: Path) -> None:
    download = FakeDownload()
    first = load_road_graph(KENGERI, data_dir=tmp_path, download=download)
    second = load_road_graph(KENGERI, data_dir=tmp_path, download=download)
    assert len(download.areas) == 1
    for node in (1, 2, 3):
        assert first.neighbours(node) == second.neighbours(node)


def test_cache_is_written_inside_the_data_folder_only(tmp_path: Path) -> None:
    load_road_graph(KENGERI, data_dir=tmp_path, download=FakeDownload())
    assert cached_files(tmp_path) == ["cache/graph.graphml"]


def test_changing_the_area_downloads_again(tmp_path: Path) -> None:
    download = FakeDownload()
    other = BoundingBox(north=12.95, south=12.90, east=77.55, west=77.50)
    load_road_graph(KENGERI, data_dir=tmp_path, download=download)
    load_road_graph(other, data_dir=tmp_path, download=download)
    load_road_graph(other, data_dir=tmp_path, download=download)
    assert download.areas == [KENGERI, other]


def test_failed_download_keeps_the_old_cache(tmp_path: Path) -> None:
    def broken(area: Area) -> nx.MultiDiGraph:
        raise ConnectionError("offline")

    load_road_graph(KENGERI, data_dir=tmp_path, download=FakeDownload())
    with pytest.raises(ConnectionError):
        load_road_graph("Mysuru, India", data_dir=tmp_path, download=broken)
    assert load_road_graph(KENGERI, data_dir=tmp_path, download=broken).has_node(1)


def test_failed_save_leaves_no_half_written_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def disk_full(graph: object, filepath: Path) -> None:
        filepath.write_text("<half a file", encoding="utf-8")
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(ox, "save_graphml", disk_full)
        with pytest.raises(OSError, match="disk full"):
            load_road_graph(KENGERI, data_dir=tmp_path, download=FakeDownload())
    download = FakeDownload()
    assert load_road_graph(KENGERI, data_dir=tmp_path, download=download).has_node(1)
    assert len(download.areas) == 1


# ------------------------------------------------------------ area


@pytest.mark.parametrize(
    ("north", "south", "east", "west"),
    [
        (12.8, 12.9, 77.5, 77.4),  # north below south
        (12.9, 12.9, 77.5, 77.4),  # no height
        (12.9, 12.8, 77.4, 77.5),  # east left of west
        (91.0, 12.8, 77.5, 77.4),
        (12.9, -91.0, 77.5, 77.4),
        (12.9, 12.8, 181.0, 77.4),
        (12.9, 12.8, 77.5, -181.0),
        (math.nan, 12.8, 77.5, 77.4),
        (12.9, 12.8, math.nan, 77.4),
    ],
)
def test_bad_bounding_box_is_rejected(north: float, south: float, east: float, west: float) -> None:
    with pytest.raises(ValueError, match="bounding box"):
        BoundingBox(north=north, south=south, east=east, west=west)


def test_empty_place_name_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="place"):
        load_road_graph("  ", data_dir=tmp_path, download=FakeDownload())


def test_bounding_box_is_sent_to_osmnx_as_west_south_east_north(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sent: dict[str, Any] = {}

    def fake(bbox: tuple[float, ...], *, network_type: str) -> nx.MultiDiGraph:
        sent.update(bbox=bbox, network_type=network_type)
        return osm_like_graph()

    monkeypatch.setattr(ox, "graph_from_bbox", fake)
    loader.download_from_osm(BoundingBox(north=4.0, south=2.0, east=3.0, west=1.0))
    assert sent == {"bbox": (1.0, 2.0, 3.0, 4.0), "network_type": "drive"}


def test_place_name_is_sent_to_osmnx(monkeypatch: pytest.MonkeyPatch) -> None:
    sent: dict[str, Any] = {}

    def fake(place: str, *, network_type: str) -> nx.MultiDiGraph:
        sent.update(place=place, network_type=network_type)
        return osm_like_graph()

    monkeypatch.setattr(ox, "graph_from_place", fake)
    loader.download_from_osm("Kengeri, Bengaluru, India")
    assert sent == {"place": "Kengeri, Bengaluru, India", "network_type": "drive"}


def test_download_does_not_leave_osmnx_cache_files(monkeypatch: pytest.MonkeyPatch) -> None:
    """Osmnx would otherwise write its own ./cache folder outside data/."""
    during_download: list[bool] = []

    def fake(bbox: tuple[float, ...], *, network_type: str) -> nx.MultiDiGraph:
        during_download.append(ox.settings.use_cache)
        return osm_like_graph()

    monkeypatch.setattr(ox, "graph_from_bbox", fake)
    loader.download_from_osm(KENGERI)
    assert during_download == [False]
