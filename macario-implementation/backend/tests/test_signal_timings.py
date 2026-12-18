# backend/tests/test_signal_timings.py   (owner: Macario)
"""The signal-timing endpoint re-checks every row and never places junctions on the map."""
import json

from app.signal_timings import load_signal_timings


def _write(tmp_path, timings):
    folder = tmp_path / "processed" / "traffic_signals"
    folder.mkdir(parents=True)
    doc = {"description": "test", "documents": [{"file": "X.pdf", "junction_name": "X Junction",
                                                 "geographic_coordinates": None, "timings": timings}]}
    (folder / "manual_transcriptions.json").write_text(json.dumps(doc), encoding="utf-8")


def test_recomputes_sum_check_and_reports_mismatch(tmp_path):
    _write(tmp_path, [
        {"time_from": "06:00", "time_to": "11:00", "green_s": [30, 30, 45, 60, 25],
         "exclusive_pedestrian_s": 10, "cycle_s": 200, "sum_check": "ok"},
        # Stored as ok, but 20 + 20 + 10 = 50, not 60: the stored flag must be reported as wrong.
        {"time_from": "11:00", "time_to": "16:00", "green_s": [20, 20], "exclusive_pedestrian_s": 10,
         "cycle_s": 60, "sum_check": "ok"},
    ])
    out = load_signal_timings(tmp_path)
    assert out["status"] == "ok"
    first, second = out["documents"][0]["timings"]
    assert first["sum_check_recomputed"] == "ok" and first["green_plus_pedestrian_s"] == 200
    assert second["sum_check_recomputed"] == "mismatch"
    assert out["stored_vs_recomputed_mismatches"] == 1
    # No geocoding entry exists for this junction, so it is listed but not placed on the map.
    assert out["documents"][0]["coordinates"] is None
    assert out["documents"][0]["location"]["status"] == "no_geocoding_record"
    assert out["on_map"] == 0
    assert out["current_phase"] == "not_simulated"


def test_missing_file_is_reported_not_invented(tmp_path):
    out = load_signal_timings(tmp_path)
    assert out["status"] == "missing"
    assert out["documents"] == []


def _folder(tmp_path):
    folder = tmp_path / "processed" / "traffic_signals"
    folder.mkdir(parents=True)
    return folder


def test_amber_note_blinking_rows_and_geocoding_join(tmp_path):
    folder = _folder(tmp_path)
    review = {"description": "review", "documents": [
        {"file": "A and B Junctions.pdf", "junction_name": "A Junction", "inventory_junction": "A",
         "amber_s_per_phase": 4, "timings": [
             # 25 + 60 + 15 + 8 = 108; + 3 phases x 4 s amber = 120
             {"time_from": "07:00", "time_to": "08:30", "green_s": [25, 60, 15], "exclusive_pedestrian_s": 8,
              "cycle_s": 120, "sum_check": "ok_with_stated_amber"},
             {"time_from": "11:30", "time_to": "16:00", "mode": "blinking", "green_s": None,
              "exclusive_pedestrian_s": None, "cycle_s": None, "sum_check": "not_applicable"}]},
        {"file": "A and B Junctions.pdf", "junction_name": "B Junction", "inventory_junction": "B",
         "timings": [{"time_from": "07:00", "time_to": "08:00", "green_s": [50, 50],
                      "exclusive_pedestrian_s": 10, "cycle_s": 110, "sum_check": "ok"}]},
        {"file": "A and B Junctions.pdf", "junction_name": "C Junction", "inventory_junction": None,
         "timings": []},
    ]}
    (folder / "review_transcriptions.json").write_text(json.dumps(review), encoding="utf-8")
    (folder / "geocoding_results.json").write_text(json.dumps({"junctions": [
        {"junction_name": "A", "status": "accepted", "detail": "one match", "pdf_files": ["A and B Junctions.pdf"]},
        {"junction_name": "B", "status": "ambiguous", "detail": "4 candidates", "pdf_files": ["A and B Junctions.pdf"]},
    ]}), encoding="utf-8")
    (folder / "signal_junctions_geocoded.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "Point", "coordinates": [77.6, 12.97]},
         "properties": {"junction_name": "A", "geocoding_confidence": "high", "source": "OSM Nominatim"}}]}),
        encoding="utf-8")
    out = load_signal_timings(tmp_path)
    a, b, c = out["documents"]
    assert [t["sum_check_recomputed"] for t in a["timings"]] == ["ok_with_stated_amber", "not_applicable"]
    assert out["stored_vs_recomputed_mismatches"] == 0
    # An accepted geocode that was never compared with its PDF is not placed.
    assert a["coordinates"] is None and a["location"]["status"] == "location_not_verified"
    assert out["on_map"] == 0

    def checks(*entries):
        (folder / "geocode_source_check.json").write_text(json.dumps({"checks": list(entries)}), encoding="utf-8")
        return load_signal_timings(tmp_path)

    # Unclear against the PDF: not placed, and the reason is reported.
    out = checks({"junction_name": "A", "pdf_file": "A and B Junctions.pdf", "verdict": "unclear",
                  "result": "unclear", "reason": "road-level match only"})
    a = out["documents"][0]
    assert a["coordinates"] is None and a["location"]["status"] == "location_unclear"
    assert "road-level" in a["location"]["detail"] and out["on_map"] == 0

    # Confirmed against the PDF: placed.
    out = checks({"junction_name": "A", "pdf_file": "A and B Junctions.pdf", "verdict": "confirmed", "result": "consistent"})
    a, b, c = out["documents"]
    assert a["coordinates"] == {"lat": 12.97, "lon": 77.6} and a["location"]["confidence"] == "high"
    assert a["location"]["source_check"] == "confirmed"
    # An ambiguous geocode is reported with its status and is not placed.
    assert b["coordinates"] is None and b["location"]["status"] == "ambiguous"
    assert c["location"]["status"] == "no_geocoding_record"
    assert out["on_map"] == 1

    # A geocode that contradicts the PDF's own text is rejected and the junction is not placed.
    (folder / "geocode_source_check.json").write_text(json.dumps({"checks": [
        {"junction_name": "A", "pdf_file": "A and B Junctions.pdf", "result": "conflict",
         "reason": "matched a same-named road elsewhere", "geocode_matched": "A Road, far away"}]}), encoding="utf-8")
    out = load_signal_timings(tmp_path)
    a = out["documents"][0]
    assert a["coordinates"] is None and a["location"]["status"] == "rejected_source_conflict"
    assert "same-named road" in a["location"]["detail"]
    assert out["on_map"] == 0
