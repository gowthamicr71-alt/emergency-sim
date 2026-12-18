// IncidentPanel — the incident queue. Cards show severity, status and location; each card is a button
// so it can be reached and selected by keyboard. Filters and sort are kept from the table version.
import { useMemo, useState } from "react";
import { INCIDENT_STATUS_LABEL, INCIDENT_TYPE_LABEL, durationText, isCritical, timeOfDay } from "../format.js";

const FILTERS = [
  { id: "all", label: "All" },
  { id: "waiting", label: "Waiting" },
  { id: "critical", label: "Critical" },
  { id: "assigned", label: "Assigned" },
  { id: "on_scene", label: "On scene" },
];
const SORTS = {
  priority: { label: "Priority", cmp: (a, b) => (isCritical(b) - isCritical(a)) || (b.severity - a.severity) || (a.id - b.id) },
  reported: { label: "Reported (newest first)", cmp: (a, b) => (b.reported_at ?? 0) - (a.reported_at ?? 0) },
  eta: { label: "ETA (shortest first)", cmp: (a, b) => (a.eta_s ?? Infinity) - (b.eta_s ?? Infinity) },
};

export default function IncidentPanel({ incidents, selectedId, onSelect }) {
  const [filter, setFilter] = useState("all");
  const [sort, setSort] = useState("priority");

  const rows = useMemo(() => {
    const keep = (i) => {
      if (filter === "all") return true;
      if (filter === "critical") return isCritical(i);
      return i.status === filter;
    };
    return incidents.filter(keep).sort(SORTS[sort].cmp);
  }, [incidents, filter, sort]);

  const counts = useMemo(() => ({
    all: incidents.length,
    waiting: incidents.filter((i) => i.status === "waiting").length,
    critical: incidents.filter(isCritical).length,
    assigned: incidents.filter((i) => i.status === "assigned").length,
    on_scene: incidents.filter((i) => i.status === "on_scene").length,
  }), [incidents]);

  return (
    <section className="panel incidents" aria-labelledby="incidents-title">
      <div className="panel-head">
        <h2 id="incidents-title">Incident queue <span className="count">{rows.length} shown</span></h2>
        <label className="inline">
          <span className="sr-only">Sort incidents</span>
          <select value={sort} onChange={(e) => setSort(e.target.value)}>
            {Object.entries(SORTS).map(([k, v]) => <option key={k} value={k}>{v.label}</option>)}
          </select>
        </label>
      </div>

      <div className="chips" role="group" aria-label="Filter incidents">
        {FILTERS.map((f) => (
          <button key={f.id} type="button" className={`chip${filter === f.id ? " is-on" : ""}`}
            aria-pressed={filter === f.id} onClick={() => setFilter(f.id)}>
            {f.label} <span className="chip-count">{counts[f.id]}</span>
          </button>
        ))}
      </div>

      {incidents.length === 0 ? (
        <p className="empty">No active incidents. Click the map to report one, or let the generator create them.</p>
      ) : rows.length === 0 ? (
        <p className="empty">No incidents match this filter.</p>
      ) : (
        <ul className="queue" role="list" aria-label={`Incident queue, ${rows.length} shown, scrollable`}>
          {rows.map((i) => {
            const crit = isCritical(i);
            const selected = selectedId === i.id;
            const type = INCIDENT_TYPE_LABEL[i.type] || i.type;
            const status = INCIDENT_STATUS_LABEL[i.status] || i.status;
            return (
              <li key={i.id}>
                <button type="button"
                  className={`queue-card${crit ? " is-critical" : ""}${selected ? " is-selected" : ""}`}
                  aria-pressed={selected}
                  aria-label={`Incident ${i.id}, ${type}, severity ${i.severity} of 5, ${status}${crit ? ", critical" : ""}`}
                  onClick={() => onSelect(i.id)}>
                  <span className="card-top">
                    <span className="card-id">#{i.id}</span>
                    <span className={`badge sev-badge sev-${i.severity}`}>
                      Severity {i.severity}/5
                    </span>
                    {crit && <span className="badge crit-badge">Critical</span>}
                    <span className={`badge status-badge status-${i.status}`}>{status}</span>
                  </span>
                  <span className="card-title">{type}</span>
                  <span className="card-meta">
                    <span>{i.unit_id ? `Unit ${i.unit_id}` : "No unit yet"}</span>
                    <span>{i.status === "waiting" ? "ETA —" : `ETA ${durationText(i.eta_s)}`}</span>
                    <span>Reported {timeOfDay(i.reported_at)}</span>
                  </span>
                  <span className="card-loc mono">{i.lat.toFixed(4)}, {i.lon.toFixed(4)}</span>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
