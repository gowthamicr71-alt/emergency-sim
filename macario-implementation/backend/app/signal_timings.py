# backend/app/signal_timings.py   (owner: Macario)
"""Read-only signal timing tables transcribed from the OpenCity PDFs, joined with their geocoding.

These are signal-plan timings for named junctions. They are NOT the simulated phase state that
Ryan's engine or the dashboard uses, and they are kept separate from it. No current or next phase
is derived from them: the tables give no offsets or start times, so a phase clock would be invented.

Two transcription files are read:
  manual_transcriptions.json  PDFs with no text layer (read visually)
  review_transcriptions.json  PDFs whose text layer the parser could not use (read visually)

Each timed row is checked again here: greens plus the exclusive pedestrian time must equal the
printed cycle, or equal it once a printed amber note is added per vehicle phase. The stored flag is
compared with the recomputed one, and a disagreement is reported, never silently corrected.

Locations come only from the geocoding step (signal_junctions_geocoded.geojson for accepted
junctions, geocoding_results.json for the status of the rest). A junction without an accepted
geocode keeps coordinates = None and is not placed on the map.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

FOLDER = Path("processed") / "traffic_signals"
SOURCES = (("manual_transcriptions.json", "no_text_pdf"), ("review_transcriptions.json", "needs_review_pdf"))
FILE = FOLDER / SOURCES[0][0]   # kept for callers that name the original file


def _check(timing: dict[str, Any], amber: int | None) -> dict[str, Any]:
    if timing.get("mode") == "blinking" or timing.get("cycle_s") is None:
        return {"green_plus_pedestrian_s": None, "sum_check_recomputed": "not_applicable"}
    greens = [int(g) for g in timing.get("green_s") or []]
    ped = int(timing.get("exclusive_pedestrian_s") or 0)
    cycle = int(timing["cycle_s"])
    total = sum(greens) + ped
    if total == cycle:
        result = "ok"
    elif amber and total + int(amber) * len(greens) == cycle:
        result = "ok_with_stated_amber"
    else:
        result = "mismatch"
    return {"green_plus_pedestrian_s": total, "sum_check_recomputed": result}


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _geocoding(folder: Path) -> tuple[list[dict], dict[str, dict]]:
    results = (_load_json(folder / "geocoding_results.json") or {}).get("junctions", [])
    accepted = {}
    gj = _load_json(folder / "signal_junctions_geocoded.geojson") or {}
    for f in gj.get("features", []):
        props = f.get("properties", {})
        lon, lat = f["geometry"]["coordinates"]
        accepted[props.get("junction_name")] = {"lat": float(lat), "lon": float(lon), **props}
    return results, accepted


def _geo_record(doc: dict, results: list[dict]) -> dict | None:
    """The geocoding record for this table: by inventory name, else by name prefix within the same PDF."""
    same_file = [r for r in results if doc.get("file") in (r.get("pdf_files") or [])]
    inv = doc.get("inventory_junction")
    if "inventory_junction" in doc:
        return next((r for r in same_file if r.get("junction_name") == inv), None) if inv else None
    name = (doc.get("junction_name") or "").lower()
    return next((r for r in same_file if name.startswith((r.get("junction_name") or "").lower())), None)


def _source_checks(folder: Path) -> dict[tuple[str, str], dict]:
    raw = _load_json(folder / "geocode_source_check.json") or {}
    return {(c.get("junction_name"), c.get("pdf_file")): c for c in raw.get("checks", [])}


_LEGACY_RESULT = {"conflict": "wrong", "consistent_road": "confirmed", "consistent_locality": "unclear"}


def _verdict(check: dict | None) -> str | None:
    """confirmed, wrong or unclear for one source check (older files carry only 'result')."""
    if not check:
        return None
    return check.get("verdict") or _LEGACY_RESULT.get(check.get("result"), "unclear")


def _location(doc: dict, results: list[dict], accepted: dict[str, dict],
              checks: dict[tuple[str, str], dict]) -> dict[str, Any]:
    rec = _geo_record(doc, results)
    if rec is None:
        return {"status": "no_geocoding_record", "lat": None, "lon": None, "confidence": None,
                "detail": "This junction has no entry in the geocoding inventory."}
    name = rec.get("junction_name")
    acc = accepted.get(name) if rec.get("status") == "accepted" or name in accepted else None
    if acc is None:
        return {"status": rec.get("status"), "lat": None, "lon": None, "confidence": None,
                "detail": rec.get("detail"), "geocoded_name": name}
    check = checks.get((name, doc.get("file")))
    verdict = _verdict(check)
    if verdict == "wrong":
        # The geocode contradicts the PDF's own road and police-area text: do not place it.
        return {"status": "rejected_source_conflict", "lat": None, "lon": None, "confidence": None,
                "detail": f"Geocode rejected: {check.get('reason')}", "geocoded_name": name,
                "rejected_match": check.get("geocode_matched")}
    if verdict != "confirmed":
        # Unclear, or never compared with the PDF: an unverified point is not placed.
        reason = check.get("reason") if check else "The geocode has not been compared with its source PDF."
        return {"status": "location_unclear" if check else "location_not_verified", "lat": None, "lon": None,
                "confidence": None, "detail": f"Geocode not used: {reason}", "geocoded_name": name,
                "unused_match": acc.get("nominatim_display_name")}
    return {"status": "accepted", "lat": acc["lat"], "lon": acc["lon"],
            "source_check": verdict,
            "confidence": acc.get("geocoding_confidence"), "detail": rec.get("detail"),
            "geocoded_name": name, "matched_place": acc.get("nominatim_display_name"),
            "road_node_distance_m": acc.get("road_node_distance_m"),
            "source": acc.get("source"), "licence": acc.get("licence")}


def load_signal_timings(data_dir: Path) -> dict[str, Any]:
    folder = data_dir / FOLDER
    present = [(name, kind) for name, kind in SOURCES if (folder / name).exists()]
    if not present:
        return {"description": None, "documents": [], "status": "missing",
                "reason": f"{SOURCES[0][0]} not found"}
    results, accepted = _geocoding(folder)
    checks = _source_checks(folder)
    documents: list[dict[str, Any]] = []
    descriptions: dict[str, str | None] = {}
    mismatches = 0
    for name, kind in present:
        raw = json.loads((folder / name).read_text(encoding="utf-8"))
        descriptions[kind] = raw.get("description")
        for doc in raw.get("documents", []):
            amber = doc.get("amber_s_per_phase")
            timings = []
            for t in doc.get("timings", []):
                checked = _check(t, amber)
                if checked["sum_check_recomputed"] != t.get("sum_check"):
                    mismatches += 1
                timings.append({**t, **checked})
            loc = _location(doc, results, accepted, checks)
            coords = {"lat": loc["lat"], "lon": loc["lon"]} if loc["status"] == "accepted" else None
            documents.append({**{k: v for k, v in doc.items() if k != "timings"}, "source_set": kind,
                              "location": loc, "coordinates": coords, "timings": timings})
    placed = sum(1 for d in documents if d["coordinates"])
    return {"description": descriptions.get("no_text_pdf") or next(iter(descriptions.values()), None),
            "descriptions": descriptions, "status": "ok", "documents": documents,
            "stored_vs_recomputed_mismatches": mismatches, "on_map": placed,
            "current_phase": "not_simulated",
            "note": ("Only junctions whose geocode was confirmed against the source PDF are placed on the map. The plan tables give no "
                     "offsets, so no current or next phase is shown.")}
