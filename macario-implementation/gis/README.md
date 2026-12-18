# GIS (QGIS) guide

There is **no QGIS project file (`.qgz`) in this folder**. One has to be saved from QGIS itself;
[project_setup.md](project_setup.md) explains how to build it in about 10 minutes.

## Layers available now

| Layer | File | CRS | Status |
|---|---|---|---|
| Stations | `../data/stations.geojson` | EPSG:4326 | illustrative locations |
| Roads | `../data/roads.geojson` | EPSG:4326 | **synthetic grid**, not real streets |
| Hotspots | `../data/hotspots.geojson` | EPSG:4326 | empty until Gowthami's hotspot script writes it |

Regenerate the station and road layers with `python scripts/export_geojson.py`.
GeoJSON coordinates are `[lon, lat]`. QGIS reads them correctly with no settings needed.

## What the map is for in the report
1. A figure of the study area (Jayanagar) with stations over an OpenStreetMap basemap.
2. After integration: Ryan's real road graph exported to GeoJSON, coloured by congestion at 09:00
   (attribute from `log_traffic`), and Gowthami's hotspot centres.
3. A coverage sketch: 1 km buffers around each station type.

## Exporting Ryan's real road graph (after integration)
Use the same function as `scripts/export_geojson.py::roads_geojson`. It only needs `graph.pos` and
`graph.adj`, which Ryan's `RoadGraph` provides, so pass his graph instead of `SyntheticRoadGraph()`.
