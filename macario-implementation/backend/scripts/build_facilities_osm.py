# backend/scripts/build_facilities_osm.py   (owner: Macario)
"""City-wide reference dataset of hospitals, police stations and fire stations (OpenStreetMap).

    python scripts/build_facilities_osm.py          (from backend/, needs network access once)

Source: OpenStreetMap amenity=hospital | police | fire_station, queried inside the city box (the same box
as the road graph) through osmnx's Overpass interface. Split into four tiles to keep each query small;
results are de-duplicated by OSM element id.

Output (not the operational fleet):
  data/facilities_osm.geojson       GeoJSON FeatureCollection, [lon, lat] points
  data/facilities_provenance.json   what was queried, when, counts, licence and attribution

These facilities are a reference layer only. They are not Ryan's 9 operational stations and are not
dispatch bases in the simulation. OSM tags are incomplete, so the set is not a complete census.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
DATA = BACKEND.parent / "data"   # the app reads PROJECT_ROOT/data (config.py)
OUT_GEOJSON = DATA / "facilities_osm.geojson"
OUT_PROV = DATA / "facilities_provenance.json"
CITY_BOX = {"north": 13.14, "south": 12.83, "east": 77.78, "west": 77.46}   # same as the road graph
TAGS = {"amenity": ["hospital", "police", "fire_station"]}
CATEGORY = {"hospital": "hospital", "police": "police_station", "fire_station": "fire_station"}


def tiles(box: dict, n: int = 2):
    lat_step = (box["north"] - box["south"]) / n
    lon_step = (box["east"] - box["west"]) / n
    for i in range(n):
        for j in range(n):
            s = box["south"] + i * lat_step
            w = box["west"] + j * lon_step
            yield (w, s, w + lon_step, s + lat_step)   # osmnx: (left, bottom, right, top)


def _query_with_backoff(ox, bbox, attempts: int = 8):
    """The public Overpass server answers 502 when busy. Retry with exponential backoff; never fake data."""
    import time
    wait = 30.0
    for attempt in range(1, attempts + 1):
        try:
            return ox.features.features_from_bbox(bbox=bbox, tags=TAGS)
        except Exception as exc:  # noqa: BLE001 - network/server errors only; the final error is raised
            if attempt == attempts:
                raise
            print(f"attempt {attempt} failed ({type(exc).__name__}); retrying in {wait:.0f} s", flush=True)
            time.sleep(wait)
            wait = min(wait * 2, 600.0)


def main() -> int:
    import osmnx as ox

    seen: dict[str, dict] = {}
    per_tile = []
    for bbox in tiles(CITY_BOX):
        gdf = _query_with_backoff(ox, bbox)
        count = 0
        for idx, row in gdf.iterrows():
            amenity = row.get("amenity")
            if amenity not in CATEGORY:
                continue
            geom = row.geometry
            point = geom if geom.geom_type == "Point" else geom.representative_point()
            osm_id = f"{idx[0]}/{idx[1]}" if isinstance(idx, tuple) else str(idx)
            if osm_id in seen:
                continue
            seen[osm_id] = {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [round(point.x, 7), round(point.y, 7)]},
                "properties": {"category": CATEGORY[amenity], "osm_tag": f"amenity={amenity}",
                               "name": None if str(row.get("name", "nan")) == "nan" else str(row.get("name")),
                               "osm_id": osm_id, "geometry_type": geom.geom_type,
                               "data_source": "OpenStreetMap (Overpass via osmnx)"},
            }
            count += 1
        per_tile.append({"bbox_w_s_e_n": [round(v, 5) for v in bbox], "elements_kept": count})

    features = sorted(seen.values(), key=lambda f: (f["properties"]["category"], f["properties"]["osm_id"]))
    DATA.mkdir(parents=True, exist_ok=True)
    OUT_GEOJSON.write_text(json.dumps({"type": "FeatureCollection", "features": features}, indent=1),
                           encoding="utf-8")
    by_cat: dict[str, int] = {}
    for f in features:
        by_cat[f["properties"]["category"]] = by_cat.get(f["properties"]["category"], 0) + 1
    prov = {
        "layer": "city-wide facilities (reference only)",
        "source": "OpenStreetMap contributors via Overpass (osmnx " + ox.__version__ + ")",
        "licence": "ODbL 1.0",
        "attribution": "Map data (c) OpenStreetMap contributors, ODbL 1.0",
        "tags": TAGS, "city_box": CITY_BOX, "tiles": per_tile,
        "retrieved_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "features": len(features), "by_category": by_cat,
        "caveat": "OSM tags are incomplete; this is not a complete census of facilities. "
                  "These are not Ryan's 9 operational stations and not dispatch bases.",
    }
    OUT_PROV.write_text(json.dumps(prov, indent=2), encoding="utf-8")
    print(json.dumps(prov, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
