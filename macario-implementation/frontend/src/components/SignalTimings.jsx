// SignalTimings — signal plan timings transcribed from the OpenCity PDFs (GET /signal-timings).
// These are signal-plan tables for named junctions. They are not the simulated phase state. Only
// junctions whose geocode was confirmed against the PDF have a location; the rest show their geocoding status. No current
// or next phase is shown, because the tables give no offsets to run a phase clock from.
import { useEffect, useMemo, useState } from "react";
import { api } from "../api.js";

const SUM_LABEL = {
  ok: "ok",
  ok_with_stated_amber: "ok (with printed amber)",
  not_applicable: "—",
  mismatch: "mismatch",
};
const DAY_LABEL = { unspecified: "Not stated", weekdays: "Weekdays", sunday: "Sunday", saturday_sunday: "Sat & Sun" };
const GEO_LABEL = {
  accepted: "Accepted",
  ambiguous: "Ambiguous (several candidates)",
  unresolved: "Unresolved",
  not_queried: "Not queried",
  no_geocoding_record: "Not in the geocoding inventory",
  rejected_source_conflict: "Geocode rejected (contradicts the PDF)",
  location_unclear: "Geocode not used (match unclear against the PDF)",
  location_not_verified: "Geocode not used (not checked against the PDF)",
};

function Location({ loc }) {
  if (!loc) return <>Unresolved</>;
  if (loc.status === "accepted") {
    return <>{loc.lat.toFixed(5)}, {loc.lon.toFixed(5)}</>;
  }
  return <>{GEO_LABEL[loc.status] || loc.status} — not placed on the map</>;
}

export default function SignalTimings() {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [query, setQuery] = useState("");
  const [placement, setPlacement] = useState("all");

  useEffect(() => {
    api.signalTimings().then(setData).catch((e) => setError(e.message));
  }, []);

  const docs = useMemo(() => {
    if (!data?.documents) return [];
    const q = query.trim().toLowerCase();
    return data.documents.filter((d) => {
      if (placement === "placed" && !d.coordinates) return false;
      if (placement === "unplaced" && d.coordinates) return false;
      if (!q) return true;
      return [d.junction_name, d.file, d.police_area].some((s) => (s || "").toLowerCase().includes(q));
    });
  }, [data, query, placement]);

  if (error) {
    return (
      <section className="panel" aria-labelledby="signals-title">
        <h2 id="signals-title">Signal timings</h2>
        <p className="error" role="alert">Could not load signal timings: {error}</p>
      </section>
    );
  }
  if (data === null) {
    return <section className="panel"><h2 id="signals-title">Signal timings</h2><p className="muted" role="status">Loading…</p></section>;
  }
  if (data.status !== "ok") {
    return <section className="panel"><h2 id="signals-title">Signal timings</h2><p className="empty">{data.reason}</p></section>;
  }

  const total = data.documents.length;
  return (
    <section className="panel" aria-labelledby="signals-title">
      <h2 id="signals-title">Signal timings</h2>
      <p className="scope">
        Plan timings read from the OpenCity PDFs. Each table is a single-reviewer visual transcription
        (not OCR, not independently checked). Day type is "Not stated" unless the source says otherwise.
        Only junctions whose geocode was confirmed against the PDF's own junction, road and police-station
        text are placed on the map ({data.on_map} of {total}); the rest are listed here only. Simulated signal phases are separate and are not these timings.
      </p>
      <p className="scope">
        Current or next phase: not shown. The tables give no offsets or start times, so a phase clock would be invented.
      </p>
      <p className="scope">
        Sum check (greens + exclusive pedestrian = cycle, or equal once a printed amber note is added) recomputed
        here: {data.stored_vs_recomputed_mismatches === 0
          ? "all stored flags agree" : `${data.stored_vs_recomputed_mismatches} stored flag(s) disagree`}.
      </p>
      <div className="signal-filters">
        <label>
          <span>Find junction</span>
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Name, PDF or police station" />
        </label>
        <label>
          <span>Location</span>
          <select value={placement} onChange={(e) => setPlacement(e.target.value)}>
            <option value="all">All junctions</option>
            <option value="placed">Placed on the map</option>
            <option value="unplaced">Location unresolved</option>
          </select>
        </label>
        <span className="muted" role="status">{docs.length} of {total} shown</span>
      </div>
      {docs.map((doc) => (
        // One PDF can hold two junctions, so the file name alone is not a unique key.
        <div key={`${doc.file}|${doc.junction_name}`} className="signal-doc">
          <h3>{doc.junction_name}</h3>
          <dl className="signal-meta">
            {doc.police_area && <><dt>Police area</dt><dd>{doc.police_area}{doc.control_mode ? ` · ${doc.control_mode}` : ""}</dd></>}
            <dt>Source document</dt><dd>{doc.file} · page {doc.page}</dd>
            <dt>Extraction confidence</dt><dd>{doc.extraction_confidence}</dd>
            <dt>Location</dt><dd><Location loc={doc.location} /></dd>
            <dt>Geographic match confidence</dt>
            <dd>{doc.location?.status === "accepted"
              ? (doc.location.confidence || "accepted")
              : (doc.location?.detail || GEO_LABEL[doc.location?.status] || "none")}</dd>
          </dl>
          {doc.notes && <p className="scope">{doc.notes}</p>}
          <div className="table-scroll" tabIndex={0} role="region" aria-label={`${doc.junction_name} timing table, scrollable`}>
            <table className="compact">
              <thead>
                <tr>
                  <th scope="col">From</th><th scope="col">To</th><th scope="col">Day</th><th scope="col">Greens (s)</th>
                  <th scope="col">Pedestrian (s)</th><th scope="col">Cycle (s)</th><th scope="col">Sum check</th>
                </tr>
              </thead>
              <tbody>
                {doc.timings.map((t, i) => (
                  <tr key={`${t.time_from}-${t.time_to}-${t.day_type || ""}-${i}`}>
                    <td>{t.time_from}</td><td>{t.time_to}</td>
                    <td>{DAY_LABEL[t.day_type] || t.day_type || "Not stated"}</td>
                    {t.mode === "blinking" ? (
                      <td colSpan={3}>Blinking mode (no cycle)</td>
                    ) : (
                      <>
                        <td>{(t.green_s || []).join(" / ")}</td>
                        <td>{t.exclusive_pedestrian_s ?? "—"}</td>
                        <td>{t.cycle_s}</td>
                      </>
                    )}
                    <td className={t.sum_check_recomputed === "mismatch" ? "alert-text" : "ok-text"}>
                      {SUM_LABEL[t.sum_check_recomputed] || t.sum_check_recomputed}
                      {t.sum_check_recomputed !== t.sum_check ? " (stored flag differs)" : ""}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
    </section>
  );
}
