// DetailPanel — details of the selected incident, unit or station (from the map or a list).
import { INCIDENT_STATUS_LABEL, INCIDENT_TYPE_LABEL, STATION_TYPE_LABEL, UNIT_STATUS_LABEL, UNIT_TYPE_LABEL, durationText, timeOfDay } from "../format.js";

const FACILITY_LABEL = { hospital: "Hospital", police_station: "Police station", fire_station: "Fire station" };

function Field({ label, children }) {
  return (
    <>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </>
  );
}

export default function DetailPanel({ selection, snap, onClear }) {
  if (!selection) {
    return (
      <section className="panel detail" aria-labelledby="detail-title">
        <h2 id="detail-title">Selection</h2>
        <p className="empty">Select an incident, unit or station on the map or in a list to see its details.</p>
      </section>
    );
  }

  let body = null;
  let heading = "";
  if (selection.kind === "incident") {
    const i = snap.incidents.find((x) => x.id === selection.id);
    heading = i ? `Incident #${i.id}` : "Incident";
    body = i ? (
      <dl>
        <Field label="Type">{INCIDENT_TYPE_LABEL[i.type] || i.type}</Field>
        <Field label="Severity">{i.severity} of 5</Field>
        <Field label="Status">{INCIDENT_STATUS_LABEL[i.status] || i.status}</Field>
        <Field label="Reported at (sim)">{timeOfDay(i.reported_at)}</Field>
        <Field label="Assigned unit">{i.unit_id ? `Unit ${i.unit_id}` : "None yet"}</Field>
        <Field label="ETA">{i.status === "waiting" ? "Not dispatched" : durationText(i.eta_s)}</Field>
        <Field label="Location">{i.lat.toFixed(5)}, {i.lon.toFixed(5)}</Field>
      </dl>
    ) : <p className="empty">This incident is closed or no longer on the map.</p>;
  } else if (selection.kind === "unit") {
    const u = snap.units.find((x) => x.id === selection.id);
    heading = u ? `${UNIT_TYPE_LABEL[u.type] || u.type} ${u.id}` : "Unit";
    body = u ? (
      <dl>
        <Field label="Type">{UNIT_TYPE_LABEL[u.type] || u.type}</Field>
        <Field label="Availability">{u.status === "idle" ? "Available" : "Busy"}</Field>
        <Field label="Status">{UNIT_STATUS_LABEL[u.status] || u.status}</Field>
        <Field label="Assigned incident">{u.incident_id ? `#${u.incident_id}` : "None"}</Field>
        <Field label="Position">{u.lat.toFixed(5)}, {u.lon.toFixed(5)}</Field>
      </dl>
    ) : <p className="empty">This unit is no longer in the fleet.</p>;
  } else if (selection.kind === "facility") {
    // Reference facility from OpenStreetMap. Not an operational station; no simulated vehicles.
    const p = selection.feature?.properties || {};
    const [lon, lat] = selection.feature?.geometry?.coordinates || [];
    heading = p.name || "Unnamed facility";
    body = selection.feature ? (
      <dl>
        <Field label="Category">{FACILITY_LABEL[p.category] || p.category}</Field>
        <Field label="Name">{p.name || "Not recorded in the source"}</Field>
        <Field label="Address">{p.address || "Not in this project's OpenStreetMap extract (addresses were not exported)"}</Field>
        <Field label="Source">{p.data_source} · {p.osm_tag} · {p.osm_id}</Field>
        <Field label="Location">{lat.toFixed(5)}, {lon.toFixed(5)}</Field>
        <Field label="Role">Reference only: not an operational station and not a dispatch base</Field>
      </dl>
    ) : null;
  } else if (selection.kind === "station") {
    const s = snap.stations.find((x) => x.id === selection.id);
    heading = s ? s.name : "Station";
    body = s ? (
      <dl>
        <Field label="Type">{STATION_TYPE_LABEL[s.type] || s.type}</Field>
        <Field label="Location">{s.lat.toFixed(5)}, {s.lon.toFixed(5)}</Field>
      </dl>
    ) : null;
  }

  return (
    <section className="panel detail" aria-labelledby="detail-title" aria-live="polite">
      <div className="panel-head">
        <h2 id="detail-title">{heading}</h2>
        <button type="button" onClick={onClear} aria-label="Clear selection">Clear</button>
      </div>
      {body}
    </section>
  );
}
