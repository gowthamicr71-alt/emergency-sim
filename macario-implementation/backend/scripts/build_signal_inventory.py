# backend/scripts/build_signal_inventory.py   (owner: Macario)
"""Junction inventory for the OpenCity signal timing PDFs, with the status of every junction.

    python scripts/build_signal_inventory.py    (from backend/)

Inputs (already produced, not re-read from the PDFs here):
  data/processed/traffic_signals/extraction_report.json     text extraction and junction headers (124 PDFs)
  data/processed/traffic_signals/parsed_timings.json       automatic row parser with the sum check
  data/processed/traffic_signals/manual_transcriptions.json visual transcriptions (single reviewer)

Output: data/processed/traffic_signals/junction_inventory.json

Junction names come from the PDF file names ("X and Y Junctions.pdf" = two junctions), which are cleaner
than the extracted header text. Extracted headers are kept only as a cross-check (header_match), because
pdftotext mixes phase-table fragments into them.

Statuses:
  timing_status  manual_visual   visual transcription exists (single reviewer)
                 parsed_ok       automatic rows accepted, all sum checks pass
                 parsed_partial  automatic rows accepted, but some rows fail the sum check
                 needs_review    rows found, none accepted
                 none            no timing rows found
  geo_status     unresolved      no PDF contains coordinates; nothing is geocoded here
"""
from __future__ import annotations

import json
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
TS = BACKEND.parent / "data" / "processed" / "traffic_signals"
OUT = TS / "junction_inventory.json"
PHASE_NOISE = re.compile(r"(\b[A-Z]\b\s+){2,}|\bRL\b|\bRS\b|\bLS\b|\bEXCLUSIVE\b")
JUNCTION_WORD = re.compile(r"JUNCTION|CIRCLE|CROSS|ROAD|STAND|TANK|BUNK|CHOWK|SIGNAL|JN\b", re.I)


def names_from_filename(stem: str) -> list[str]:
    """'14th Cross Peenya and Bagalgunte Junctions' -> ['14th Cross Peenya', 'Bagalgunte']."""
    s = re.sub(r"\s*Junctions?\s*$", "", stem, flags=re.I).strip()
    parts = re.split(r"\s+and\s+", s, flags=re.I)
    return [p.strip() for p in parts if p.strip()]


def clean_headers(headers: list[str]) -> list[str]:
    """Keep header lines that look like a junction name; drop phase-table fragments."""
    out = []
    for h in headers:
        h = h.strip()
        if PHASE_NOISE.search(h) or not JUNCTION_WORD.search(h):
            continue
        name = h.split(",")[0].strip()
        if name and name not in out:
            out.append(name)
    return out


def header_match(stem: str, headers: list[str]) -> str | None:
    key = stem.upper().split()[-1] if stem.split() else stem.upper()
    for h in headers:
        if key and key in h.upper():
            return h
    return None


def main() -> None:
    report = json.loads((TS / "extraction_report.json").read_text(encoding="utf-8"))["documents"]
    parsed = {f["file"]: f for f in json.loads((TS / "parsed_timings.json").read_text(encoding="utf-8"))["files"]}
    manual = {d["file"] for d in json.loads((TS / "manual_transcriptions.json").read_text(encoding="utf-8"))["documents"]}

    pdfs, junctions = [], []
    for doc in report:
        f = doc["file"]
        stem = Path(f).stem
        p = parsed.get(f, {})
        if f in manual:
            status = "manual_visual"
        elif p.get("accepted_rows", 0) > 0 and p.get("mismatched_rows", 0) == 0:
            status = "parsed_ok"
        elif p.get("accepted_rows", 0) > 0:
            status = "parsed_partial"
        elif p.get("candidate_rows", 0) > 0 or p.get("mismatched_rows", 0) > 0:
            status = "needs_review"
        else:
            status = "none"
        headers = clean_headers(doc.get("junction_headers") or [])
        pdfs.append({"file": f, "text_status": doc.get("status"), "timing_status": status,
                     "accepted_rows": p.get("accepted_rows", 0), "mismatched_rows": p.get("mismatched_rows", 0),
                     "candidate_rows": p.get("candidate_rows", 0), "header_candidates": headers})
        for name in names_from_filename(stem):
            junctions.append({"junction": name, "file": f, "timing_status": status,
                              "header_match": header_match(name, headers),
                              "geo_status": "unresolved", "coordinates": None})

    counts: dict[str, int] = {}
    for p in pdfs:
        counts[p["timing_status"]] = counts.get(p["timing_status"], 0) + 1
    jcounts: dict[str, int] = {}
    for j in junctions:
        jcounts[j["timing_status"]] = jcounts.get(j["timing_status"], 0) + 1
    out = {
        "pdf_count": len(pdfs),
        "pdf_timing_status_counts": counts,
        "junction_count": len(junctions),
        "junction_timing_status_counts": jcounts,
        "unresolved_junction_count": sum(1 for j in junctions if j["geo_status"] == "unresolved"),
        "pdfs": pdfs,
        "junctions": junctions,
        "policy": "No source PDF contains coordinates. Junction locations are unresolved. Nominatim has not been "
                  "used; it needs the owner's approval first.",
    }
    OUT.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("pdfs", "junctions")}, indent=2))


if __name__ == "__main__":
    main()
