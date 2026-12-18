// FleetPanel — every emergency unit from the engine, with totals. Out-of-service is not modelled by
// Ryan's engine, so it is reported as not supported rather than shown as zero.
import { UNIT_STATUS_LABEL, UNIT_TYPE_LABEL } from "../format.js";

const GROUPS = [
  { id: "idle", label: "Available", match: (u) => u.status === "idle" },
  { id: "busy", label: "Busy", match: (u) => u.status !== "idle" },
];

export default function FleetPanel({ units, selectedId, onSelect }) {
  const total = units.length;
  const available = units.filter((u) => u.status === "idle").length;
  const busy = total - available;
  const byType = Object.keys(UNIT_TYPE_LABEL).map((t) => ({
    type: t,
    total: units.filter((u) => u.type === t).length,
    available: units.filter((u) => u.type === t && u.status === "idle").length,
  }));

  return (
    <section className="panel fleet" aria-labelledby="fleet-title">
      <h2 id="fleet-title">Fleet</h2>
      <dl className="fleet-summary">
        <div><dt>Total units</dt><dd>{total}</dd></div>
        <div><dt>Available</dt><dd>{available}</dd></div>
        <div><dt>Busy</dt><dd>{busy}</dd></div>
        <div><dt>Out of service</dt><dd className="muted" title="Ryan's engine does not model unit outages">not modelled</dd></div>
      </dl>

      <table className="compact">
        <caption className="sr-only">Units by type</caption>
        <thead><tr><th scope="col">Type</th><th scope="col">Total</th><th scope="col">Available</th></tr></thead>
        <tbody>
          {byType.map((r) => (
            <tr key={r.type}><td>{UNIT_TYPE_LABEL[r.type]}</td><td>{r.total}</td><td>{r.available}</td></tr>
          ))}
        </tbody>
      </table>

      {GROUPS.map((g) => {
        const list = units.filter(g.match);
        return (
          <details key={g.id} className="unit-group" open={g.id === "busy"}>
            <summary>{g.label} <span className="count">{list.length}</span></summary>
            {list.length === 0 ? (
              <p className="empty">None.</p>
            ) : (
              <ul className="unit-list">
                {list.map((u) => (
                  <li key={u.id}>
                    <button type="button" className={`row-btn${selectedId === u.id ? " is-selected" : ""}`}
                      aria-pressed={selectedId === u.id} onClick={() => onSelect(u.id)}>
                      <span className="unit-name">{UNIT_TYPE_LABEL[u.type] || u.type} {u.id}</span>
                      <span className="unit-state">{UNIT_STATUS_LABEL[u.status] || u.status}{u.incident_id ? ` · #${u.incident_id}` : ""}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </details>
        );
      })}
    </section>
  );
}
