"""Inventory of the OpenCity Bengaluru traffic signal timing PDFs.

Reads data/raw/opencity_signal_pdfs/*.pdf and data/processed/traffic_signals/text/*.txt (made with
`pdftotext -layout`), and writes data/processed/traffic_signals/extraction_report.json.
Each PDF is classified as text, partial (little text), or no_text (needs OCR or visual inspection).
Junction headers are the upper-case lines that contain the word JUNCTION or CROSS or CIRCLE.
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "opencity_signal_pdfs"
TXT = ROOT / "data" / "processed" / "traffic_signals" / "text"
OUT = ROOT / "data" / "processed" / "traffic_signals" / "extraction_report.json"
HEADER = re.compile(r"[A-Z][A-Z .&\-']*(JUNCTION|CROSS|CIRCLE)[A-Z ,.\-()&']*")


def pages(pdf: Path) -> int | None:
    try:
        out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, timeout=60).stdout
        m = re.search(r"Pages:\s+(\d+)", out)
        return int(m.group(1)) if m else None
    except (OSError, subprocess.SubprocessError):
        return None


def headers(text: str) -> list[str]:
    found = []
    for line in text.splitlines():
        for m in HEADER.finditer(line.strip()):
            s = re.sub(r"\s{2,}", " ", m.group(0)).strip(" ,.-")
            if 6 <= len(s) <= 120 and s not in found:
                found.append(s)
    return found


def main() -> None:
    rows = []
    for pdf in sorted(RAW.glob("*.pdf")):
        txt_path = TXT / (pdf.stem + ".txt")
        text = txt_path.read_text(encoding="utf-8", errors="replace") if txt_path.exists() else ""
        chars = len(re.sub(r"\s", "", text))
        status = "text" if chars >= 400 else ("partial" if chars > 0 else "no_text")
        rows.append({
            "file": pdf.name, "pages": pages(pdf), "text_chars": chars, "status": status,
            "junction_headers": headers(text), "has_timing_table": bool(re.search(r"TIMINGS", text)),
            "needs_ocr_or_visual_check": status != "text",
        })
    summary = {s: sum(1 for r in rows if r["status"] == s) for s in ("text", "partial", "no_text")}
    report = {"pdf_count": len(rows), "status_counts": summary, "documents": rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"pdf_count": len(rows), "status_counts": summary,
                      "junction_headers_total": sum(len(r["junction_headers"]) for r in rows)}, indent=2))


if __name__ == "__main__":
    main()
