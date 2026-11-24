"""Loads the real road network from OpenStreetMap and keeps a local copy.

The map is downloaded once and saved to ``data/cache/graph.graphml``. The file
name is fixed, so no user input is ever used in a file path.

Thread safety: call this once at start-up, before other threads exist.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import osmnx as ox

from sim.road_graph import Edge, RoadGraph

DATA_DIR = Path(__file__).resolve().parents[1] / "data"

# Name under which the area is stored inside the cached file.
_AREA_ATTRIBUTE = "dispatch_area"


@dataclass(frozen=True)
class BoundingBox:
    """A rectangle on the map, in degrees."""

    north: float
    south: float
    east: float
    west: float

    def __post_init__(self) -> None:
        """Reject impossible rectangles (NaN fails these checks too)."""
        if not -90 <= self.south < self.north <= 90:
            raise ValueError("bounding box needs -90 <= south < north <= 90")
        if not -180 <= self.west < self.east <= 180:
            raise ValueError("bounding box needs -180 <= west < east <= 180")


# The part of the map to load: a rectangle or a place name.
Area = BoundingBox | str

# About 5 km x 5 km around Kengeri, Bengaluru.
KENGERI = BoundingBox(north=12.94, south=12.89, east=77.51, west=77.46)


def load_road_graph(
    area: Area = KENGERI,
    data_dir: Path = DATA_DIR,
    download: Callable[[Area], Any] | None = None,
) -> RoadGraph:
    """Return the road network of ``area``, using the saved copy if it matches.

    ``download`` can be replaced in tests so that they never use the network.
    """
    if isinstance(area, str) and not area.strip():
        raise ValueError("place name must not be empty")
    cache_file = data_dir / "cache" / "graph.graphml"

    if cache_file.exists():
        cached = ox.load_graphml(cache_file)
        if cached.graph.get(_AREA_ATTRIBUTE) == repr(area):
            return _to_road_graph(cached)

    osm_graph = _prepare((download or download_from_osm)(area))
    osm_graph.graph[_AREA_ATTRIBUTE] = repr(area)
    _save(osm_graph, cache_file)
    return _to_road_graph(osm_graph)


def download_from_osm(area: Area) -> Any:
    """Download the roads open to cars from OpenStreetMap (needs internet)."""
    # We keep our own copy, so osmnx must not create its own ./cache folder.
    ox.settings.use_cache = False
    if isinstance(area, BoundingBox):
        box = (area.west, area.south, area.east, area.north)  # the order osmnx expects
        return ox.graph_from_bbox(box, network_type="drive")
    return ox.graph_from_place(area, network_type="drive")


def _prepare(osm_graph: Any) -> Any:
    """Keep the fully connected part of the map and add travel times.

    Cutting a rectangle out of a map leaves one-way roads at the border that
    can be entered but not left. Keeping the largest strongly connected part
    guarantees that every node can reach every other node.
    """
    connected = ox.truncate.largest_component(osm_graph, strongly=True)
    # Roads without a speed limit get the average of their road type.
    return ox.add_edge_travel_times(ox.add_edge_speeds(connected))


def _save(osm_graph: Any, cache_file: Path) -> None:
    """Save the map so that the cache is always complete or missing.

    The data goes to a temporary file first. ``os.replace`` then swaps it in as
    one step, so a crash can never leave half a map behind.
    """
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    temporary_file = cache_file.with_suffix(".tmp")
    ox.save_graphml(osm_graph, temporary_file)
    os.replace(temporary_file, cache_file)


def _to_road_graph(osm_graph: Any) -> RoadGraph:
    """Copy an osmnx graph into our own RoadGraph."""
    graph = RoadGraph()
    for node_id, data in osm_graph.nodes(data=True):
        graph.add_node(int(node_id), float(data["y"]), float(data["x"]))  # y = lat, x = lon
    for u, v, key, data in osm_graph.edges(keys=True, data=True):
        if u == v:
            continue  # a road back to its own start is never part of a fastest route
        start, end = osm_graph.nodes[u], osm_graph.nodes[v]
        graph.add_edge(
            Edge(
                u=int(u),
                v=int(v),
                key=int(key),
                length_m=float(data["length"]),
                base_time_s=float(data["travel_time"]),
                u_lat=float(start["y"]),
                u_lon=float(start["x"]),
                v_lat=float(end["y"]),
                v_lon=float(end["x"]),
            )
        )
    return graph
