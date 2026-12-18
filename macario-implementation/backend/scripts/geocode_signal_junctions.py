# backend/scripts/geocode_signal_junctions.py   (owner: Macario)
"""Geocode the unresolved Bengaluru traffic-signal junction names with OpenStreetMap Nominatim.

Approved by the project owner for this task only (signal junction coordinates). Not used for facilities.

    python scripts/geocode_signal_junctions.py query   # network: one request per second, cached
    python scripts/geocode_signal_junctions.py match   # offline: verify against the OSM road graph

Stage 1 (query) is sequential, sleeps so requests are at least 1.1 s apart, sends a descriptive User-Agent,
and caches every response (including empty responses and errors) in
data/processed/traffic_signals/geocode_cache.json. Rerunning does not query a cached name again.

Stage 2 (match) never accepts a locality or any non-highway result. A candidate is accepted automatically
only when all of these hold:
  - Nominatim class is "highway" (a road or junction object, not a suburb or place centroid);
  - it lies inside the project city box;
  - it shares a significant word with the junction name;
  - it lies within 100 m of a node of the OSM road graph (maps-cache/city/cache/graph.graphml);
  - it is the only candidate that passes.
Several passing candidates are flagged ambiguous for manual review. Nothing is invented: if no candidate
passes, the junction stays unresolved.

Outputs (data/processed/traffic_signals/):
  geocode_cache.json, geocoding_results.json, signal_junctions_geocoded.geojson (accepted only),
  manual_review.json, geocoding_report.md
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
TS = ROOT / "data" / "processed" / "traffic_signals"
INVENTORY = TS / "junction_inventory.json"
CACHE = TS / "geocode_cache.json"
RESULTS = TS / "geocoding_results.json"
GEOJSON = TS / "signal_junctions_geocoded.geojson"
REVIEW = TS / "manual_review.json"
REPORT = TS / "geocoding_report.md"
GRAPH = ROOT.parent / "maps-cache" / "city" / "cache" / "graph.graphml"

ENDPOINT = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "EmergencyDispatchCapstone/1.0 (local academic project; traffic signal junction geocoding; no personal data)"
CITY_BOX = {"west": 77.46, "south": 12.83, "east": 77.78, "north": 13.14}   # lon/lat, same as the road graph
MAX_ROAD_DISTANCE_M = 100.0
STOPWORDS = {"junction", "junctions", "road", "roads", "circle", "cross", "main", "police", "station", "block",
             "near", "the", "and", "of", "outer", "ring", "rd", "stage", "bus", "stand", "sector", "layout",
             "north", "south", "east", "west", "back", "gate", "temple", "bridge", "signal", "traffic"}


def clean_name(raw: str) -> str:
    """Remove stray brackets and trailing punctuation from extracted names; never add text."""
    s = re.sub(r"\(.*?\)", " ", raw)
    s = s.replace("(", " ").replace(")", " ")
    s = re.sub(r"\s+", " ", s).strip(" -,.")
    return s


def query_for(name: str) -> str:
    return f"{name}, Bengaluru, Karnataka, India"


def load_inventory() -> dict[str, list[dict]]:
    inv = json.loads(INVENTORY.read_text(encoding="utf-8"))
    groups: dict[str, list[dict]] = {}
    for j in inv["junctions"]:
        groups.setdefault(clean_name(j["junction"]), []).append(j)
    return groups


def query_stage() -> None:
    groups = load_inventory()
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    names = [n for n in groups if len(re.sub(r"[^A-Za-z]", "", n)) >= 4]
    todo = [n for n in names if query_for(n) not in cache]
    print(f"junction names: {len(groups)}; queryable: {len(names)}; to query now: {len(todo)}", flush=True)
    last = 0.0
    for i, name in enumerate(todo, 1):
        q = query_for(name)
        wait = 1.1 - (time.monotonic() - last)
        if wait > 0:
            time.sleep(wait)
        url = ENDPOINT + "?" + urllib.parse.urlencode({"q": q, "format": "jsonv2", "limit": 5, "addressdetails": 0})
        retrieved = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "en"})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = json.loads(r.read().decode("utf-8"))
            entry = {"query": q, "retrieved_at": retrieved, "status": "ok", "results": [
                {"display_name": x.get("display_name"), "lat": float(x["lat"]), "lon": float(x["lon"]),
                 # jsonv2 names the OSM key "category"; the json format calls it "class".
                 "class": x.get("category") or x.get("class"), "type": x.get("type"), "osm_type": x.get("osm_type"),
                 "osm_id": x.get("osm_id"), "importance": x.get("importance")} for x in raw]}
        except Exception as exc:  # noqa: BLE001 - cache the failure so it is not retried blindly
            entry = {"query": q, "retrieved_at": retrieved, "status": "error",
                     "error": type(exc).__name__, "results": []}
        last = time.monotonic()
        cache[q] = entry
        if i % 10 == 0 or i == len(todo):
            CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8")
            print(f"{i}/{len(todo)} queried", flush=True)
    CACHE.write_text(json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8")
    print("query stage done", flush=True)


def _graph_nodes() -> list[tuple[float, float]]:
    """Lon/lat of every node in the OSM road graph, read from the GraphML file (x = lon, y = lat)."""
    ns = "{http://graphml.graphdrawing.org/xmlns}"
    keys: dict[str, str] = {}
    pts: list[tuple[float, float]] = []
    x = y = None
    in_node = False
    for event, el in ET.iterparse(GRAPH, events=("start", "end")):
        tag = el.tag.replace(ns, "")
        if event == "start" and tag == "key" and el.get("for") == "node":
            keys[el.get("id")] = el.get("attr.name")
        elif event == "start" and tag == "node":
            in_node = True
            x = y = None
        elif event == "end" and tag == "data" and in_node:
            name = keys.get(el.get("key"))
            if name == "x":
                x = float(el.text)
            elif name == "y":
                y = float(el.text)
        elif event == "end" and tag == "node":
            if x is not None and y is not None:
                pts.append((x, y))
            in_node = False
            el.clear()
    return pts


def _to_m(lon: float, lat: float, lat0: float) -> tuple[float, float]:
    return (lon * math.cos(math.radians(lat0)) * 111_320.0, lat * 110_574.0)


def _tokens(name: str) -> set[str]:
    return {t for t in re.findall(r"[a-z]+", name.lower()) if len(t) >= 4 and t not in STOPWORDS}


def match_stage() -> None:
    from scipy.spatial import cKDTree
    groups = load_inventory()
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    print("reading OSM road graph nodes ...", flush=True)
    nodes = _graph_nodes()
    lat0 = 12.97
    xy = [_to_m(lon, lat, lat0) for lon, lat in nodes]
    tree = cKDTree(xy)
    print(f"road graph nodes: {len(nodes)}", flush=True)

    results, features, review = [], [], []
    counts = {"accepted": 0, "ambiguous": 0, "unresolved": 0, "not_queried": 0}
    for name, rows in sorted(groups.items()):
        q = query_for(name)
        if q not in cache:
            status, detail, cands = "not_queried", "name too short to query", []
        else:
            entry = cache[q]
            if entry["status"] != "ok":
                status, detail, cands = "unresolved", f"query failed: {entry.get('error')}", []
            else:
                cands = []
                for r in entry["results"]:
                    if r["class"] != "highway":
                        continue
                    if not (CITY_BOX["west"] <= r["lon"] <= CITY_BOX["east"] and CITY_BOX["south"] <= r["lat"] <= CITY_BOX["north"]):
                        continue
                    toks = _tokens(name)
                    if not toks or not any(t in (r["display_name"] or "").lower() for t in toks):
                        continue
                    d, _ = tree.query(_to_m(r["lon"], r["lat"], lat0))
                    if d <= MAX_ROAD_DISTANCE_M:
                        cands.append({**r, "road_node_distance_m": round(float(d), 1)})
                if len(cands) == 1:
                    status, detail = "accepted", "one highway candidate with name match within 100 m of the road graph"
                elif len(cands) > 1:
                    status, detail = "ambiguous", f"{len(cands)} candidates pass; manual review"
                else:
                    status, detail = "unresolved", "no highway candidate with name match near the road graph"
        counts[status] += 1
        rec = {"junction_name": name, "query": q, "status": status, "detail": detail,
               "pdf_files": sorted({r["file"] for r in rows}),
               "candidates": cands if status != "unresolved" else [],
               "accepted": cands[0] if status == "accepted" else None}
        results.append(rec)
        if status == "accepted":
            c = cands[0]
            features.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [c["lon"], c["lat"]]},
                             "properties": {"junction_name": name, "pdf_files": rec["pdf_files"],
                                            "nominatim_display_name": c["display_name"], "osm_type": c["osm_type"],
                                            "osm_id": c["osm_id"], "road_node_distance_m": c["road_node_distance_m"],
                                            "geocoding_confidence": "high (single name-matched highway within 100 m of road graph)",
                                            "geocoded_at": cache[q]["retrieved_at"], "source": "OpenStreetMap Nominatim",
                                            "licence": "Map data (c) OpenStreetMap contributors, ODbL 1.0"}})
        elif status == "ambiguous":
            review.append(rec)

    RESULTS.write_text(json.dumps({"counts": counts, "junctions": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    GEOJSON.write_text(json.dumps({"type": "FeatureCollection", "features": features}, indent=1, ensure_ascii=False), encoding="utf-8")
    REVIEW.write_text(json.dumps(review, indent=2, ensure_ascii=False), encoding="utf-8")
    REPORT.write_text(
        "# Signal junction geocoding report\n\n"
        f"Queried names: {sum(1 for r in results if r['status'] != 'not_queried')} of {len(groups)} unique cleaned names. "
        f"Source: OpenStreetMap Nominatim (approved by the owner for signal junctions only). Attribution: "
        "(c) OpenStreetMap contributors, ODbL 1.0. Usage: one request per second, single thread, cached.\n\n"
        f"- accepted (high confidence): {counts['accepted']}\n"
        f"- ambiguous (manual review): {counts['ambiguous']}\n"
        f"- unresolved: {counts['unresolved']}\n"
        f"- not queried (name too short): {counts['not_queried']}\n\n"
        "Nominatim returns suburb and locality centroids for most names. Those are rejected, because a locality "
        "centre is not a junction. Unresolved junctions have no coordinates in this project.\n",
        encoding="utf-8")
    print(json.dumps(counts, indent=2), flush=True)


if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else ""
    if stage == "query":
        query_stage()
    elif stage == "match":
        match_stage()
    else:
        print(__doc__)
        sys.exit(2)
