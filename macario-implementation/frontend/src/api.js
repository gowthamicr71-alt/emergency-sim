// src/api.js — every call to the FastAPI server goes through here.
export const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");
export const WS_URL = API_URL.replace(/^http/, "ws") + "/ws";

async function request(method, path, body) {
  const res = await fetch(API_URL + path, {
    method,
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try {
    data = await res.json();
  } catch {
    /* empty body */
  }
  if (!res.ok) {
    // FastAPI puts a string (engine error) or a list (validation errors) in `detail`.
    const d = data && data.detail;
    const msg = Array.isArray(d) ? d.map((e) => e.msg).join("; ") : d || res.statusText;
    throw new Error(msg);
  }
  return data;
}

export const api = {
  control: (action, extra = {}) => request("POST", "/control", { action, ...extra }),
  addIncident: (lat, lon, type, severity) =>
    request("POST", "/incidents", { lat, lon, type, ...(severity ? { severity } : {}) }),
  addJam: (lat, lon, factor, minutes) => request("POST", "/jams", { lat, lon, factor, minutes }),
  health: () => request("GET", "/health"),
  results: () => request("GET", "/results"),
  hotspots: () => request("GET", "/hotspots"),
  facilities: () => request("GET", "/facilities"),
  signalTimings: () => request("GET", "/signal-timings"),
};
