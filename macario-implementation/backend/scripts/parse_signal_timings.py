"""Parse the timing-table rows from the OpenCity signal PDFs that have extractable text.

Input : data/processed/traffic_signals/text/*.txt   (made with `pdftotext -layout`)
Output: data/processed/traffic_signals/parsed_timings.json

A timing row looks like:  "07:00  08:00   40   20   30   10   100"  (or with values in brackets).
A row is accepted only when the green values plus the exclusive-pedestrian value equal the printed
cycle time (the sum check). Rows that fail the check, and files with no accepted rows, are written
to the review list. Nothing is corrected or guessed. Values in brackets are kept as a separate
"bracketed" set and are not interpreted (their meaning is not stated in the text).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TXT = ROOT / "data" / "processed" / "traffic_signals" / "text"
OUT = ROOT / "data" / "processed" / "traffic_signals" / "parsed_timings.json"

TIME_ROW = re.compile(r"(\d{2}:\d{2})\s+(\d{2}:\d{2})\s+(.*)$")
NUM = re.compile(r"(\d{1,3})(?:\s*\((\d{1,3})\))?")


def parse_line(line: str):
    m = TIME_ROW.search(line)
    if not m:
        return None
    t_from, t_to, rest = m.groups()
    tokens = [(int(a), int(b) if b else None) for a, b in NUM.findall(rest)]
    tokens = [t for t in tokens if t[0] is not None]
    if len(tokens) < 3:
        return None
    primary = [t[0] for t in tokens]
    bracket = [t[1] for t in tokens]
    cycle = primary[-1]
    greens_and_ped = primary[:-1]
    # Exclusive pedestrian is the last value before the cycle. Sum check: greens + ped == cycle.
    ok = sum(greens_and_ped) == cycle
    return {
        "time_from": t_from, "time_to": t_to,
        "values": primary, "cycle_s": cycle,
        "bracketed_values": bracket if any(b is not None for b in bracket) else None,
        "sum_check": "ok" if ok else "mismatch",
    }


def parse_file(path: Path) -> dict:
    rows = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        r = parse_line(line)
        if r:
            rows.append(r)
    accepted = [r for r in rows if r["sum_check"] == "ok"]
    return {
        "file": path.stem + ".pdf",
        "candidate_rows": len(rows),
        "accepted_rows": len(accepted),
        "mismatched_rows": len(rows) - len(accepted),
        "status": "accepted" if accepted and not (len(rows) - len(accepted)) else
                  ("partial" if accepted else "needs_review"),
        "rows": rows,
    }


def main() -> None:
    files = sorted(TXT.glob("*.txt"))
    results = [parse_file(p) for p in files if p.stat().st_size > 0]
    summary = {
        "files_with_text": len(results),
        "accepted": sum(1 for r in results if r["status"] == "accepted"),
        "partial": sum(1 for r in results if r["status"] == "partial"),
        "needs_review": sum(1 for r in results if r["status"] == "needs_review"),
        "accepted_rows_total": sum(r["accepted_rows"] for r in results),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"summary": summary, "files": results}, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
