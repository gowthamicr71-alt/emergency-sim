// Controls — the command bar: start/pause, speed, strategy, and what a map click does.
import { useState } from "react";
import { api } from "../api.js";
import { INCIDENT_TYPE_LABEL, simClock } from "../format.js";

const SPEEDS = [1, 10, 30, 60, 120];
const INCIDENT_TYPES = Object.keys(INCIDENT_TYPE_LABEL);

export default function Controls({ snap, clickMode, setClickMode, incidentType, setIncidentType,
                                   severity, setSeverity, onError }) {
  const [busy, setBusy] = useState(false);

  const send = async (fn) => {
    setBusy(true);
    try {
      await fn();
    } catch (e) {
      onError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="command-bar" aria-label="Simulation controls">
      <div className="clock-block">
        <span className="clock" aria-live="off">{simClock(snap.sim_time)}</span>
        <span className={`badge ${snap.paused ? "paused" : "running"}`} role="status">
          {snap.paused ? "Paused" : "Running"}
        </span>
      </div>

      <div className="control-group">
        <button type="button" disabled={busy} onClick={() => send(() => api.control(snap.paused ? "start" : "pause"))}
          aria-label={snap.paused ? "Start simulation" : "Pause simulation"}>
          {snap.paused ? "▶ Start" : "⏸ Pause"}
        </button>
        <label>
          <span>Speed</span>
          <select value={snap.speed} disabled={busy}
            onChange={(e) => send(() => api.control("speed", { speed: Number(e.target.value) }))}>
            {[...new Set([...SPEEDS, snap.speed])].sort((a, b) => a - b).map((s) => (
              <option key={s} value={s}>{s}×</option>
            ))}
          </select>
        </label>
        <label>
          <span>Strategy</span>
          <select className="strategy-select" value={snap.strategy} disabled={busy}
            onChange={(e) => {
              if (window.confirm("Switching strategy starts a new run. Continue?")) {
                send(() => api.control("strategy", { strategy: e.target.value }));
              }
            }}>
            <option value="naive">Naive (nearest, FIFO)</option>
            <option value="smart">Smart (severity + traffic)</option>
          </select>
        </label>
      </div>

      <fieldset className="control-group click-mode">
        <legend>Map click</legend>
        {[["incident", "Add incident"], ["jam", "Add traffic jam"], ["none", "Do nothing"]].map(([m, label]) => (
          <label key={m} className="radio">
            <input type="radio" name="clickMode" value={m} checked={clickMode === m} onChange={() => setClickMode(m)} />
            {label}
          </label>
        ))}
      </fieldset>

      {clickMode === "incident" && (
        <div className="control-group">
          <label>
            <span>Incident type</span>
            <select value={incidentType} onChange={(e) => setIncidentType(e.target.value)}>
              {INCIDENT_TYPES.map((t) => <option key={t} value={t}>{INCIDENT_TYPE_LABEL[t]}</option>)}
            </select>
          </label>
          <label>
            <span>Severity</span>
            <select value={severity} onChange={(e) => setSeverity(e.target.value)}>
              <option value="">Engine default</option>
              {[1, 2, 3, 4, 5].map((s) => <option key={s} value={s}>{s} of 5</option>)}
            </select>
          </label>
        </div>
      )}
    </section>
  );
}
