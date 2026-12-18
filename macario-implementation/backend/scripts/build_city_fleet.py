"""Build the city-wide demo fleet from data/facilities_osm.geojson.

    python scripts/build_city_fleet.py                       # write the CSV and the review files
    python scripts/build_city_fleet.py --snap MAP_CACHE_DIR  # also snap every station to the city graph

Rules (a simulation assumption, not real deployment data):
  * every OSM police station -> 1 police car; every OSM fire station -> 1 fire engine
  * hospitals: kept only if named, the name says "hospital" (or "nursing home"), and the name is not a
    specialty or non-emergency facility (clinic, pharmacy, lab, diagnostic, dental, eye, skin, physio,
    ayurveda, homeopathy, veterinary and similar). Duplicates (same name within 500 m) are merged.
    Each kept hospital -> 1 ambulance.
Output (data/stations.csv is never touched):
  data/stations_city.csv            Ryan's station format: station_id,name,type,lat,lon,units
  data/stations_city_review.json    every hospital with keep/exclude and the reason; counts; snap results
  data/stations_city_review.md      the same, readable
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
SRC = DATA / "facilities_osm.geojson"
OUT_CSV = DATA / "stations_city.csv"
OUT_JSON = DATA / "stations_city_review.json"
OUT_MD = DATA / "stations_city_review.md"

KEEP = re.compile(r"\bhospitals?\b|\bnursing\s*home\b", re.I)
EXCLUDE = [
    ("clinic", r"clinic|polyclinic"),
    ("pharmacy", r"pharma|chemist|drug|medical\s*stores?|\bmedicals\b"),
    ("lab / diagnostic", r"\blabs?\b|laborator|diagnos|scan|imaging|x-?ray|patholog"),
    ("dental", r"dental|dentist|teeth|tooth|orthodont"),
    ("eye", r"\beye\b|nethra|netra|nethralaya|vision|optic|lasik|ophthalm|retina"),
    ("skin / cosmetic", r"\bskin\b|derma|hair|cosmetic|aesthetic|laser"),
    ("physio / rehab", r"physio|rehab"),
    ("ayurveda / homeopathy / traditional", r"ayurved|homoeo|homeo|naturopath|unani|siddha|yoga|panchakarma"),
    ("veterinary", r"veterinar|\bvet\b|\bpets?\b|animal"),
]
EXCLUDE = [(label, re.compile(rx, re.I)) for label, rx in EXCLUDE]


def haversine_m(a_lat, a_lon, b_lat, b_lon):
    r = 6371000.0
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lon - a_lon)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def norm(name: str) -> str:
    n = re.sub(r",?\s*bengaluru urban$", "", name.strip(), flags=re.I)
    return re.sub(r"[^a-z0-9]+", " ", n.lower()).strip()


def hospital_verdict(name: str | None) -> tuple[bool, str]:
    name = (name or "").strip()
    if not name:
        return False, "unnamed"
    for label, rx in EXCLUDE:
        if rx.search(name):
            return False, f"excluded: {label}"
    if not KEEP.search(name):
        return False, "name does not say hospital or nursing home"
    return True, "named hospital"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--snap", metavar="MAP_CACHE_DIR", help="snap stations to Ryan's city graph in this cache")
    ap.add_argument("--ryan-repo", default="", help="Ryan's engine folder (needed with --snap)")
    args = ap.parse_args(argv)

    feats = json.load(SRC.open(encoding="utf-8"))["features"]
    police, fire, hospitals = [], [], []
    for f in feats:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"][:2]
        row = {"name": (p.get("name") or "").strip(), "osm_id": p["osm_id"], "lat": lat, "lon": lon}
        {"police_station": police, "fire_station": fire, "hospital": hospitals}[p["category"]].append(row)

    review, kept = [], []
    for h in sorted(hospitals, key=lambda r: (r["name"].lower(), r["osm_id"])):
        ok, why = hospital_verdict(h["name"])
        if ok:
            dup = next((k for k in kept if norm(k["name"]) == norm(h["name"])
                        and haversine_m(k["lat"], k["lon"], h["lat"], h["lon"]) < 500), None)
            if dup:
                ok, why = False, f"duplicate of {dup['osm_id']} (same name within 500 m)"
        review.append({**h, "keep": ok, "reason": why})
        if ok:
            kept.append(h)

    rows, sid = [], 0
    for kind, items in (("fire", fire), ("police", police), ("hospital", kept)):
        for it in sorted(items, key=lambda r: r["osm_id"]):
            sid += 1
            name = it["name"] or f"Unnamed {kind} station ({it['osm_id']})"
            rows.append({"station_id": sid, "name": name, "type": kind, "lat": round(it["lat"], 7),
                         "lon": round(it["lon"], 7), "units": 1, "osm_id": it["osm_id"]})

    snap = None
    if args.snap:
        sys.path.insert(0, args.ryan_repo)
        from sim.loader import BoundingBox, load_road_graph  # Ryan's loader, read-only
        sys.path.insert(0, str(ROOT / "backend"))
        from app.adapters.ryan_engine import OSM_BOX
        graph = load_road_graph(BoundingBox(**OSM_BOX), data_dir=Path(args.snap))
        from app.adapters import graph_index
        graph_index.attach(graph)
        dists = []
        for r in rows:
            node = graph.nearest_node(r["lat"], r["lon"])
            n_lat, n_lon = graph.position(node)
            r["node_id"] = int(node)
            r["snap_m"] = round(haversine_m(r["lat"], r["lon"], n_lat, n_lon), 1)
            dists.append(r["snap_m"])
        dists.sort()
        snap = {"stations": len(rows), "median_m": dists[len(dists) // 2], "max_m": dists[-1],
                "over_200_m": [{"name": r["name"], "snap_m": r["snap_m"]} for r in rows if r["snap_m"] > 200]}

    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["station_id", "name", "type", "lat", "lon", "units"])
        for r in rows:
            w.writerow([r["station_id"], r["name"].replace(",", " "), r["type"], r["lat"], r["lon"], r["units"]])

    counts = {"police_stations": len(police), "fire_stations": len(fire), "hospitals_in_osm": len(hospitals),
              "hospitals_kept": len(kept), "hospitals_excluded": len(hospitals) - len(kept),
              "units": len(rows)}
    excl = {}
    for r in review:
        if not r["keep"]:
            key = r["reason"].split(" of ")[0] if r["reason"].startswith("duplicate") else r["reason"]
            excl[key] = excl.get(key, 0) + 1
    OUT_JSON.write_text(json.dumps({
        "source": "data/facilities_osm.geojson (OpenStreetMap, ODbL)",
        "assumption": "One unit per facility is a simulation assumption, not real deployment data.",
        "counts": counts, "excluded_by_reason": excl, "snap": snap,
        "stations": rows, "hospital_review": review}, indent=1), encoding="utf-8")

    md = ["# City-wide demo fleet: review list", "",
          "Built by `backend/scripts/build_city_fleet.py` from `data/facilities_osm.geojson` (map data © OpenStreetMap "
          "contributors, ODbL). **One unit per facility is a simulation assumption, not real deployment data.**", "",
          f"- Police stations: {counts['police_stations']} (1 police car each)",
          f"- Fire stations: {counts['fire_stations']} (1 fire engine each)",
          f"- Hospitals in OSM: {counts['hospitals_in_osm']}; kept {counts['hospitals_kept']} (1 ambulance each), "
          f"excluded {counts['hospitals_excluded']}",
          f"- Total stations and units: {counts['units']}", ""]
    if snap:
        md += [f"Snapped to Ryan's city graph: median {snap['median_m']} m, max {snap['max_m']} m from the "
               f"nearest junction; {len(snap['over_200_m'])} stations more than 200 m away.", ""]
    md += ["## Excluded hospitals by reason", ""] + [f"- {k}: {v}" for k, v in sorted(excl.items(), key=lambda x: -x[1])]
    md += ["", "## Kept hospitals", "", "| Name | OSM id |", "|---|---|"]
    md += [f"| {r['name']} | {r['osm_id']} |" for r in review if r["keep"]]
    md += ["", "## Excluded hospitals", "", "| Name | OSM id | Reason |", "|---|---|---|"]
    md += [f"| {r['name'] or '(unnamed)'} | {r['osm_id']} | {r['reason']} |" for r in review if not r["keep"]]
    OUT_MD.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"counts": counts, "excluded_by_reason": excl, "snap": snap and {k: v for k, v in snap.items() if k != "over_200_m"},
                      "over_200_m": snap and len(snap["over_200_m"])}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
