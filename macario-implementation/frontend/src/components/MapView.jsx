// MapView — the live map. Everything is drawn from the latest snapshot ([lat, lon]) plus the
// static layers the page loads once (signals, hotspots). Markers differ by shape and letter, not only colour.
import L from "leaflet";
import { useEffect, useRef } from "react";
import MarkerClusterGroup from "react-leaflet-cluster";
import { CircleMarker, GeoJSON, MapContainer, Marker, Polyline, Popup, TileLayer, Tooltip, useMap, useMapEvents } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { INCIDENT_STATUS_LABEL, INCIDENT_TYPE_LABEL, UNIT_STATUS_LABEL, UNIT_TYPE_LABEL, STATION_TYPE_LABEL } from "../format.js";

// The full Bengaluru road graph (Ryan's OpenStreetMap network) spans about 12.83-13.14 N, 77.46-77.78 E.
const BENGALURU_CENTER = [12.9716, 77.5946];
const BENGALURU_BOUNDS = L.latLngBounds([12.83, 77.46], [13.14, 77.78]);

// Unit identity: shape + letter + colour. Plain hex, because the map draws on a canvas.
export const UNIT_STYLE = {
  ambulance: { color: "#4ea1ff", letter: "A", label: "Ambulance", shape: "circle" },
  fire_engine: { color: "#ff8a4c", letter: "F", label: "Fire engine", shape: "rounded" },
  patrol_car: { color: "#3ddc97", letter: "P", label: "Patrol car", shape: "triangle" },
};
const STATION_LETTER = { hospital: "H", fire: "F", police: "P" };
const SIGNAL_COLOR = { RED: "#ff5c5c", AMBER: "#ffc24b", GREEN: "#3ddc97" };

const unitIcon = (type, status, selected) => {
  const s = UNIT_STYLE[type] || UNIT_STYLE.ambulance;
  const idle = status === "idle";
  return L.divIcon({
    className: `unit-icon unit-${s.shape}${idle ? " is-idle" : ""}${selected ? " is-selected" : ""}`,
    html: `<span style="background:${s.color}">${s.letter}</span>`,
    iconSize: [22, 22], iconAnchor: [11, 11],
  });
};
const stationIcon = (type, selected) =>
  L.divIcon({
    className: `station-icon${selected ? " is-selected" : ""}`,
    html: `<span>${STATION_LETTER[type] || "S"}</span>`,
    iconSize: [20, 20], iconAnchor: [10, 10],
  });
const incidentIcon = (incident, selected) => {
  const crit = incident.severity >= 4 && incident.status === "waiting";
  return L.divIcon({
    className: `incident-icon${crit ? " is-critical" : ""}${selected ? " is-selected" : ""} status-${incident.status}`,
    html: `<span>${incident.severity}</span>`,
    iconSize: [24, 24], iconAnchor: [12, 12],
  });
};

function ClickHandler({ onMapClick }) {
  useMapEvents({
    click: (e) => {
      // A click on a map control (Fit city) is not a click on the map: it must not report an incident.
      if (e.originalEvent?.target?.closest?.(".map-tools")) return;
      onMapClick(e.latlng.lat, e.latlng.lng);
    },
  });
  return null;
}

// Map controls sit inside the Leaflet container. Without this, a click on them also reaches the map and,
// in "Add incident" mode, reports an incident where the control is. Leaflet's own controls do the same.
function MapTools() {
  const map = useMap();
  const ref = useRef(null);
  useEffect(() => {
    if (ref.current) L.DomEvent.disableClickPropagation(ref.current);
  }, []);
  return (
    <div className="map-tools" ref={ref}>
      <button type="button" className="map-fit" onClick={() => map.fitBounds(BENGALURU_BOUNDS)}
        aria-label="Show all of Bengaluru">Fit city</button>
    </div>
  );
}

// Reference facilities (OpenStreetMap). Each category has its own layer toggle, colour and label.
const FACILITY_STYLE = {
  hospital: { label: "Hospital", color: "#ff8fa3", layer: "facility_hospital", letter: "H" },
  police_station: { label: "Police station", color: "#7fd1ff", layer: "facility_police", letter: "P" },
  fire_station: { label: "Fire station", color: "#ffb36b", layer: "facility_fire", letter: "F" },
};
const facilityIcon = (category, selected) => {
  const s = FACILITY_STYLE[category];
  return L.divIcon({
    className: `facility-icon facility-${category}${selected ? " is-selected" : ""}`,
    html: `<span style="background:${s.color}">${s.letter}</span>`,
    iconSize: [20, 20], iconAnchor: [10, 10],
  });
};

// Road network: the engine's own city graph, one feature per OpenStreetMap road class. Display only.
const MAJOR_ROADS = new Set(["motorway", "motorway_link", "trunk", "trunk_link", "primary", "primary_link"]);
const MID_ROADS = new Set(["secondary", "secondary_link", "tertiary", "tertiary_link"]);
const roadStyle = (feature) => {
  const cls = feature?.properties?.highway;
  if (MAJOR_ROADS.has(cls)) return { color: "#5b6b82", weight: 2.5, opacity: 0.9 };
  if (MID_ROADS.has(cls)) return { color: "#5b6b82", weight: 1.5, opacity: 0.75 };
  return { color: "#5b6b82", weight: 0.6, opacity: 0.45 };
};

// Signal plan junctions: OpenCity timing tables placed only where the geocode was accepted.
const signalPlanIcon = L.divIcon({ className: "signal-plan-icon", html: "<span>T</span>", iconSize: [18, 18], iconAnchor: [9, 9] });
const cycleRange = (timings) => {
  const c = timings.map((t) => t.cycle_s).filter((x) => typeof x === "number");
  return c.length ? (Math.min(...c) === Math.max(...c) ? `${c[0]} s` : `${Math.min(...c)}–${Math.max(...c)} s`) : "no timed rows";
};

// Markers are tab stops; Leaflet itself only answers Enter for popups, so select on Enter or Space too.
const activate = (fn) => ({
  click: fn,
  keydown: (e) => {
    const key = e.originalEvent?.key;
    if (key === "Enter" || key === " ") {
      e.originalEvent.preventDefault();
      fn();
    }
  },
});

// Cluster bubbles are focusable buttons; give each one a spoken name (the default icon has none).
const clusterIcon = (cluster) => {
  const n = cluster.getChildCount();
  const size = n < 10 ? "small" : n < 100 ? "medium" : "large";
  const label = `${n} reference facilities here; press Enter to zoom in`;
  return L.divIcon({
    html: `<div><span aria-hidden="true">${n}</span><span class="sr-only">${label}</span></div>`,
    className: `marker-cluster marker-cluster-${size}`,
    iconSize: L.point(40, 40),
  });
};

// Operational fleet (stations and idle units) clusters separately from the reference facilities,
// with its own dark style, so the two are never confused. Busy units are never clustered: they move.
const fleetClusterIcon = (cluster) => {
  const n = cluster.getChildCount();
  const size = n < 10 ? "small" : n < 100 ? "medium" : "large";
  const label = `${n} stations and idle units here; press Enter to zoom in`;
  return L.divIcon({
    html: `<div><span aria-hidden="true">${n}</span><span class="sr-only">${label}</span></div>`,
    className: `fleet-cluster fleet-cluster-${size}`,
    iconSize: L.point(36, 36),
  });
};
const IDLE = new Set(["idle", "available", "at_station"]);

export default function MapView({ snap, onMapClick, layers, selection, onSelect, signals, hotspots, facilities, roads, signalPlans }) {
  const selKey = selection ? `${selection.kind}:${selection.id}` : null;

  return (
    <MapContainer center={BENGALURU_CENTER} zoom={12} minZoom={10} maxZoom={18} className="map" preferCanvas
      aria-label="Map of Bengaluru road network with live units, incidents and stations">
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <ClickHandler onMapClick={onMapClick} />
      <MapTools />

      {layers.roads && roads?.features?.length > 0 && (
        <GeoJSON key="city-roads" data={roads} style={roadStyle} interactive={false} />
      )}

      {layers.hotspots && hotspots && hotspots.features?.map((f, i) => {
        const [lon, lat] = f.geometry.coordinates;
        const n = f.properties.n_incidents || 1;
        return (
          <CircleMarker key={`h${i}`} center={[lat, lon]} radius={Math.min(10 + Math.sqrt(n) * 0.6, 38)}
            pathOptions={{ color: "#c792ff", weight: 2, dashArray: "5 4", fillColor: "#c792ff", fillOpacity: 0.08 }}>
            <Tooltip>Hotspot ({f.properties.method}) · {n} incidents</Tooltip>
          </CircleMarker>
        );
      })}

      {layers.congestion &&
        snap.congested.map((c, i) => (
          <Polyline key={`c${i}`} positions={c.coords}
            pathOptions={{ color: "#ff5c5c", weight: 2 + (c.factor - 2) * 1.5, opacity: Math.min(0.35 + (c.factor - 2) * 0.2, 0.9) }}>
            <Tooltip sticky>Congestion ×{c.factor.toFixed(1)}</Tooltip>
          </Polyline>
        ))}

      {layers.routes &&
        snap.routes.map((r) => {
          const unit = snap.units.find((u) => u.id === r.unit_id);
          const style = UNIT_STYLE[unit?.type] || UNIT_STYLE.ambulance;
          const selected = selKey === `unit:${r.unit_id}` || (unit && selKey === `incident:${unit.incident_id}`);
          return (
            <Polyline key={`r${r.unit_id}`} positions={r.coords}
              pathOptions={{ color: style.color, weight: selected ? 5 : 3, opacity: 0.9,
                dashArray: unit?.status === "returning" ? "6 6" : null }} />
          );
        })}

      {layers.signals && signals &&
        signals.features?.map((f, i) => {
          const [lon, lat] = f.geometry.coordinates;
          return (
            <CircleMarker key={`sig${i}`} center={[lat, lon]} radius={3.5}
              pathOptions={{ color: "#ffffff", weight: 1, fillColor: "#9fb4d6", fillOpacity: 1 }}>
              <Tooltip>Traffic signal (OpenStreetMap) · location only, timing not simulated</Tooltip>
            </CircleMarker>
          );
        })}

      {layers.signal_plans && signalPlans?.documents?.filter((d) => d.coordinates).map((d) => (
        <Marker key={`sp-${d.file}-${d.junction_name}`} position={[d.coordinates.lat, d.coordinates.lon]}
          icon={signalPlanIcon} title={`Signal plan: ${d.junction_name}`} alt={`Signal plan junction: ${d.junction_name}`}>
          <Popup>
            <strong>{d.junction_name}</strong><br />
            Cycle {cycleRange(d.timings)} · {d.timings.length} plan rows<br />
            Source: {d.file}, page {d.page}<br />
            Extraction confidence: {d.extraction_confidence}<br />
            Geographic match: {d.location?.confidence || "accepted"}<br />
            Current phase: not simulated (no offsets in the source)
          </Popup>
        </Marker>
      ))}

      {facilities && (
        <MarkerClusterGroup chunkedLoading maxClusterRadius={40} showCoverageOnHover={false} iconCreateFunction={clusterIcon}>
          {facilities.features?.map((f, i) => {
            const style = FACILITY_STYLE[f.properties.category];
            if (!style || !layers[style.layer]) return null;
            const [lon, lat] = f.geometry.coordinates;
            const name = f.properties.name || "Unnamed facility";
            return (
              <Marker key={`fac${f.properties.osm_id || i}`} position={[lat, lon]}
                icon={facilityIcon(f.properties.category, selKey === `facility:${f.properties.osm_id}`)}
                title={`${style.label}: ${name}`}
                eventHandlers={activate(() => onSelect({ kind: "facility", id: f.properties.osm_id, feature: f }))} />
            );
          })}
        </MarkerClusterGroup>
      )}

      {(layers.stations || layers.units) && (
        <MarkerClusterGroup chunkedLoading maxClusterRadius={45} disableClusteringAtZoom={15}
          showCoverageOnHover={false} iconCreateFunction={fleetClusterIcon}>
          {layers.stations && snap.stations.map((s) => {
          const key = `station:${s.id}`;
          return (
            <Marker key={`st${s.id}`} position={[s.lat, s.lon]} icon={stationIcon(s.type, selKey === key)}
              eventHandlers={activate(() => onSelect({ kind: "station", id: s.id }))}
              title={s.name} alt={`${STATION_TYPE_LABEL[s.type] || "Station"}: ${s.name}`}>
              <Tooltip direction="top" offset={[0, -10]}>{s.name}</Tooltip>
            </Marker>
          );
        })}
          {layers.units && snap.units.filter((u) => IDLE.has(u.status)).map((u) => {
          const style = UNIT_STYLE[u.type] || UNIT_STYLE.ambulance;
          const key = `unit:${u.id}`;
          return (
            <Marker key={`u${u.id}`} position={[u.lat, u.lon]} icon={unitIcon(u.type, u.status, selKey === key)}
              eventHandlers={activate(() => onSelect({ kind: "unit", id: u.id }))}
              alt={`${style.label} ${u.id}, ${UNIT_STATUS_LABEL[u.status] || u.status}`}>
              <Tooltip>{style.label} {u.id} · {UNIT_STATUS_LABEL[u.status] || u.status}{u.incident_id ? ` → #${u.incident_id}` : ""}</Tooltip>
            </Marker>
          );
        })}
        </MarkerClusterGroup>
      )}

      {layers.incidents &&
        snap.incidents.map((i) => {
          const key = `incident:${i.id}`;
          return (
            <Marker key={`i${i.id}`} position={[i.lat, i.lon]} icon={incidentIcon(i, selKey === key)}
              eventHandlers={activate(() => onSelect({ kind: "incident", id: i.id }))}
              alt={`Incident ${i.id}: ${INCIDENT_TYPE_LABEL[i.type] || i.type}`}>
              <Tooltip>#{i.id} {INCIDENT_TYPE_LABEL[i.type] || i.type} · severity {i.severity} · {INCIDENT_STATUS_LABEL[i.status] || i.status}</Tooltip>
            </Marker>
          );
        })}

      {layers.units &&
        snap.units.filter((u) => !IDLE.has(u.status)).map((u) => {
          const style = UNIT_STYLE[u.type] || UNIT_STYLE.ambulance;
          const key = `unit:${u.id}`;
          return (
            <Marker key={`u${u.id}`} position={[u.lat, u.lon]} icon={unitIcon(u.type, u.status, selKey === key)}
              eventHandlers={activate(() => onSelect({ kind: "unit", id: u.id }))}
              alt={`${style.label} ${u.id}, ${UNIT_STATUS_LABEL[u.status] || u.status}`}>
              <Tooltip>{style.label} {u.id} · {UNIT_STATUS_LABEL[u.status] || u.status}{u.incident_id ? ` → #${u.incident_id}` : ""}</Tooltip>
            </Marker>
          );
        })}

    </MapContainer>
  );
}
