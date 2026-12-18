// src/format.js — labels and number formats shared by the panels. Times are simulation times.

// Simulation seconds -> "Day 1, 08:05".
export function simClock(simTime) {
  const s = Math.floor(simTime) % 86400;
  const h = String(Math.floor(s / 3600)).padStart(2, "0");
  const m = String(Math.floor((s % 3600) / 60)).padStart(2, "0");
  return `Day ${Math.floor(simTime / 86400) + 1}, ${h}:${m}`;
}

// Simulation seconds -> "08:05" (time of day only, for tables).
export function timeOfDay(simTime) {
  if (simTime === null || simTime === undefined) return "—";
  const s = Math.floor(simTime) % 86400;
  return `${String(Math.floor(s / 3600)).padStart(2, "0")}:${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}`;
}

// Seconds -> "4 min 12 s" or "—".
export function durationText(seconds) {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return "—";
  const total = Math.max(0, Math.round(seconds));
  const m = Math.floor(total / 60);
  const s = total % 60;
  return m > 0 ? `${m} min ${String(s).padStart(2, "0")} s` : `${s} s`;
}

export const UNIT_TYPE_LABEL = { ambulance: "Ambulance", fire_engine: "Fire engine", patrol_car: "Patrol car" };
export const UNIT_STATUS_LABEL = {
  idle: "Available", en_route: "En route", on_scene: "On scene", returning: "Returning",
};
export const INCIDENT_STATUS_LABEL = { waiting: "Waiting for unit", assigned: "Unit assigned", on_scene: "On scene" };
export const INCIDENT_TYPE_LABEL = {
  cardiac: "Cardiac", fall: "Fall", accident: "Road accident", fire: "Fire", gas_leak: "Gas leak",
  theft: "Theft", assault: "Assault",
};
export const STATION_TYPE_LABEL = { hospital: "Hospital", fire: "Fire station", police: "Police station" };

// A critical incident is a severe one that nobody is attending yet.
export const isCritical = (i) => i.severity >= 4 && i.status === "waiting";

export const fmt1 = (v) => (v === null || v === undefined || Number.isNaN(v) ? "—" : Number(v).toFixed(1));
