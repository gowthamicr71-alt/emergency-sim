// App — one WebSocket feeds the whole page; every message replaces the snapshot.
import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import { useSimSocket } from "./useSimSocket.js";
import Controls from "./components/Controls.jsx";
import DetailPanel from "./components/DetailPanel.jsx";
import FleetPanel from "./components/FleetPanel.jsx";
import IncidentPanel from "./components/IncidentPanel.jsx";
const KpiCharts = lazy(() => import("./components/KpiCharts.jsx"));
import LayerPanel from "./components/LayerPanel.jsx";
import MapView from "./components/MapView.jsx";
const ResultsPage = lazy(() => import("./components/ResultsPage.jsx"));
import SignalTimings from "./components/SignalTimings.jsx";
import { UNIT_TYPE_LABEL, durationText, isCritical } from "./format.js";

const TABS = [
  { id: "fleet", label: "Fleet" },
  { id: "routing", label: "Dispatch & routes" },
  { id: "kpis", label: "KPIs" },
  { id: "signals", label: "Signal timings" },
];

function RoutingPanel({ snap }) {
  const busy = snap.units.filter((u) => u.incident_id);
  const incidents = new Map(snap.incidents.map((i) => [i.id, i]));
  const routes = new Map(snap.routes.map((r) => [r.unit_id, r]));
  return (
    <section className="panel" aria-labelledby="routing-title">
      <h2 id="routing-title">Dispatch &amp; routes</h2>
      <p className="scope">Routes are Ryan's fastest path on the Bengaluru road graph, with live traffic.</p>
      {busy.length === 0 ? (
        <p className="empty">No unit is assigned to an incident right now.</p>
      ) : (
        <table className="compact">
          <caption className="sr-only">Units assigned to incidents</caption>
          <thead>
            <tr><th scope="col">Unit</th><th scope="col">Incident</th><th scope="col">ETA</th><th scope="col">Route</th></tr>
          </thead>
          <tbody>
            {busy.map((u) => {
              const inc = incidents.get(u.incident_id);
              const route = routes.get(u.id);
              return (
                <tr key={u.id}>
                  <td>{UNIT_TYPE_LABEL[u.type] || u.type} {u.id}</td>
                  <td>#{u.incident_id}{inc ? ` · ${inc.status.replace("_", " ")}` : ""}</td>
                  <td>{inc && inc.eta_s !== null && inc.eta_s !== undefined ? durationText(inc.eta_s) : "—"}</td>
                  <td>{route ? `${route.coords.length} points` : u.status === "on_scene" ? "on scene" : "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      <p className="scope">Congested roads on the map: {snap.congested.length}</p>
    </section>
  );
}

// Headline numbers from the live snapshot: active incidents, critical ones, and unit load.
// Counts only what the snapshot contains; nothing is estimated.
export function KpiStrip({ snap }) {
  const active = snap.incidents.length;
  const critical = snap.incidents.filter(isCritical).length;
  const busy = snap.units.filter((u) => u.status !== "idle").length;
  const total = snap.units.length;
  const load = total ? Math.round((busy / total) * 100) : 0;
  return (
    <dl className="kpi-strip" aria-label="Live headline numbers">
      <div><dt>Active incidents</dt><dd>{active}</dd></div>
      <div className={critical ? "is-alert" : ""}><dt>Critical</dt><dd>{critical}</dd></div>
      <div><dt>Units busy</dt><dd>{busy} of {total}</dd></div>
      <div><dt>Unit load</dt><dd>{load}%</dd></div>
    </dl>
  );
}

const ENGINE_LABEL = {
  ryan: "Ryan's simulation engine",
  fake: "Development stand-in engine (not Ryan's)",
};

// The address of each page of the dashboard (the site's router serves both with this component).
const PAGE_PATH = { live: "/simulator", results: "/results" };

export default function App({ initialPage = "live" }) {
  const { snap, history, status } = useSimSocket();
  const [page, setPageState] = useState(initialPage);
  // Keep the address bar in step with the Live/Results switch, so a reload or a shared link opens the same page.
  const setPage = (next) => {
    setPageState(next);
    if (typeof window !== "undefined" && PAGE_PATH[next] && window.location.pathname !== PAGE_PATH[next]) {
      window.history.replaceState(window.history.state, "", PAGE_PATH[next]);
    }
  };
  const [tab, setTab] = useState("fleet");
  const [clickMode, setClickMode] = useState("incident");
  const [incidentType, setIncidentType] = useState("cardiac");
  const [severity, setSeverity] = useState("");
  const [layers, setLayers] = useState({
    units: true, incidents: true, stations: true, routes: true, congestion: true,
    signals: false, signal_plans: false, roads: false, hotspots: false, facility_hospital: false, facility_police: false, facility_fire: false,
    construction: false,
  });
  const [roads, setRoads] = useState(null);
  const [signalPlans, setSignalPlans] = useState(null);
  const [selection, setSelection] = useState(null);
  const [message, setMessage] = useState(null);
  const [signals, setSignals] = useState(null);
  const [hotspots, setHotspots] = useState(null);
  const [facilities, setFacilities] = useState(null);
  const tabRefs = useRef({});
  // Which engine the server runs (ENGINE=ryan or the labelled development stand-in); re-read on each reconnect.
  const [engine, setEngine] = useState(null);
  useEffect(() => {
    if (status !== "open") return;
    api.health().then((h) => setEngine(h.engine)).catch(() => setEngine(null));
  }, [status]);

  const facilityCount = (category) =>
    facilities ? facilities.features.filter((f) => f.properties.category === category).length : undefined;

  const flash = (text, kind = "error") => {
    setMessage({ text, kind });
    setTimeout(() => setMessage(null), 4000);
  };

  // Static layers are loaded once, when first turned on. Both are shown with their source.
  useEffect(() => {
    if (layers.signals && signals === null) {
      fetch("/data/signals_osm.geojson").then((r) => r.json()).then(setSignals).catch(() => setSignals({ features: [] }));
    }
  }, [layers.signals, signals]);
  // The city road layer (about 14 MB) is fetched only when the Road network layer is first turned on.
  useEffect(() => {
    if (layers.roads && roads === null) {
      fetch("/data/city-roads.geojson").then((r) => r.json()).then(setRoads).catch(() => setRoads({ features: [] }));
    }
  }, [layers.roads, roads]);
  useEffect(() => {
    if (layers.signal_plans && signalPlans === null) {
      api.signalTimings().then(setSignalPlans).catch(() => setSignalPlans({ documents: [], on_map: 0 }));
    }
  }, [layers.signal_plans, signalPlans]);
  useEffect(() => {
    if (layers.hotspots && hotspots === null) {
      api.hotspots().then(setHotspots).catch(() => setHotspots({ features: [] }));
    }
  }, [layers.hotspots, hotspots]);
  const facilityOn = layers.facility_hospital || layers.facility_police || layers.facility_fire;
  useEffect(() => {
    if (facilityOn && facilities === null) {
      api.facilities().then(setFacilities).catch(() => setFacilities({ features: [] }));
    }
  }, [facilityOn, facilities]);

  const onMapClick = async (lat, lon) => {
    try {
      if (clickMode === "incident") {
        await api.addIncident(lat, lon, incidentType, severity ? Number(severity) : undefined);
        flash("Incident reported", "ok");
      } else if (clickMode === "jam") {
        await api.addJam(lat, lon, 4.0, 15);
        flash("Traffic jam added for 15 minutes", "ok");
      }
    } catch (e) {
      flash(e.message);
    }
  };

  // Arrow keys move between tabs (WAI-ARIA tabs pattern).
  const onTabKey = (e) => {
    const i = TABS.findIndex((t) => t.id === tab);
    let next = null;
    if (e.key === "ArrowRight") next = TABS[(i + 1) % TABS.length].id;
    if (e.key === "ArrowLeft") next = TABS[(i - 1 + TABS.length) % TABS.length].id;
    if (e.key === "Home") next = TABS[0].id;
    if (e.key === "End") next = TABS[TABS.length - 1].id;
    if (next) {
      e.preventDefault();
      setTab(next);
      tabRefs.current[next]?.focus();
    }
  };

  const connText = status === "open" ? "Connected" : status === "connecting" ? "Connecting…" : "Disconnected, retrying";
  const counts = snap && {
    units: snap.units.length,
    incidents: snap.incidents.length,
    stations: snap.stations.length,
    routes: snap.routes.length,
    congestion: snap.congested.length,
    signals: signals?.features?.length,
    roads: roads?.properties?.segments,
    signal_plans: signalPlans?.on_map,
    hotspots: hotspots?.features?.length,
    facility_hospital: facilityCount("hospital"),
    facility_police: facilityCount("police_station"),
    facility_fire: facilityCount("fire_station"),
  };

  return (
    <div className="app">
      <a className="skip-link" href="#main">Skip to content</a>
      <header className="app-header">
        <div className="brand">
          <h1><a className="brand-home" href="/" title="Back to overview">Emergency Dispatch Control Centre</a></h1>
          <span className="brand-sub">Bengaluru · {ENGINE_LABEL[engine] || "engine not reported yet"}</span>
        </div>
        <nav aria-label="Main">
          <ul className="page-nav">
            <li><button type="button" className={page === "live" ? "is-active" : ""}
              aria-current={page === "live" ? "page" : undefined} onClick={() => setPage("live")}>Live</button></li>
            <li><button type="button" className={page === "results" ? "is-active" : ""}
              aria-current={page === "results" ? "page" : undefined} onClick={() => setPage("results")}>Results</button></li>
            <li className="overview-li"><a className="overview-link" href="/">Back to overview</a></li>
          </ul>
        </nav>
        {snap && <KpiStrip snap={snap} />}
        <span className={`conn ${status}`} role="status">
          <span aria-hidden="true">{status === "open" ? "●" : "○"}</span> {connText}
        </span>
      </header>

      <div className="toast-region" aria-live="polite">
        {message && <div className={`toast ${message.kind}`} role={message.kind === "error" ? "alert" : "status"}>{message.text}</div>}
      </div>

      <main id="main" className={page === "live" ? "live" : "single"} tabIndex={-1}>
        {page === "results" ? (
          <Suspense fallback={<section className="panel"><p className="empty">Loading results…</p></section>}><ResultsPage /></Suspense>
        ) : !snap ? (
          status === "closed" ? (
            <section className="panel server-down" role="alert">
              <h2>The simulation server isn't running</h2>
              <p>The live simulator needs the FastAPI backend. Start it, and this page connects by itself:</p>
              <pre><code>powershell -ExecutionPolicy Bypass -File macario-implementation\scripts\start_demo_api.ps1</code></pre>
              <p>or <code>uvicorn app.main:app</code> in <code>macario-implementation/backend</code>. Retrying every few seconds.</p>
            </section>
          ) : (
            <section className="panel">
              <p>Connecting to the simulation server…</p>
            </section>
          )
        ) : (
          <>
            <Controls snap={snap} clickMode={clickMode} setClickMode={setClickMode}
              incidentType={incidentType} setIncidentType={setIncidentType}
              severity={severity} setSeverity={setSeverity} onError={flash} />
            <div className="workspace">
              <aside className="queue-col" aria-label="Incident queue">
                <IncidentPanel incidents={snap.incidents} selectedId={selection?.kind === "incident" ? selection.id : null}
                  onSelect={(id) => setSelection({ kind: "incident", id })} />
              </aside>
              <div className="map-wrap">
                {/* Every marker is a tab stop (hundreds with reference layers on); this lets keyboard users jump past them. */}
                <a className="skip-link map-skip" href="#after-map">Skip map markers</a>
                <MapView snap={snap} onMapClick={onMapClick} layers={layers} selection={selection}
                  onSelect={setSelection} signals={signals} hotspots={hotspots} facilities={facilities} roads={roads} signalPlans={signalPlans} />
                <span id="after-map" tabIndex={-1} className="sr-only">End of map markers</span>
                <div className="map-legend" aria-label="Map legend">
                  <span><i className="lg-unit lg-ambulance" aria-hidden="true">A</i> Ambulance</span>
                  <span><i className="lg-unit lg-fire" aria-hidden="true">F</i> Fire engine</span>
                  <span><i className="lg-unit lg-patrol" aria-hidden="true">P</i> Patrol car</span>
                  <span><i className="lg-incident" aria-hidden="true">3</i> Incident (number = severity)</span>
                  <span><i className="lg-station" aria-hidden="true">H</i> Station</span>
                  <span><i className="lg-congestion" aria-hidden="true" /> Congestion</span>
                  <span><i className="lg-road" aria-hidden="true" /> Road network (engine graph)</span>
                  <span><i className="lg-signal-plan" aria-hidden="true">T</i> Signal plan junction</span>
                  <span><i className="lg-fac lg-fac-hospital" aria-hidden="true" /> Hospital (reference)</span>
                  <span><i className="lg-fac lg-fac-police" aria-hidden="true" /> Police station (reference)</span>
                  <span><i className="lg-fac lg-fac-fire" aria-hidden="true" /> Fire station (reference)</span>
                </div>
                <LayerPanel layers={layers} setLayers={setLayers} counts={counts} />
              </div>

              <aside className="side" aria-label="Operations">
                <DetailPanel selection={selection} snap={snap} onClear={() => setSelection(null)} />
                <div className="tabs" role="tablist" aria-label="Operations views" onKeyDown={onTabKey}>
                  {TABS.map((t) => (
                    <button key={t.id} id={`tab-${t.id}`} role="tab" type="button"
                      ref={(el) => { tabRefs.current[t.id] = el; }}
                      aria-selected={tab === t.id} aria-controls={`panel-${t.id}`}
                      tabIndex={tab === t.id ? 0 : -1} onClick={() => setTab(t.id)}
                      className={tab === t.id ? "is-active" : ""}>
                      {t.label}
                    </button>
                  ))}
                </div>
                <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`} className="tabpanel">
                  {tab === "fleet" && <FleetPanel units={snap.units} selectedId={selection?.kind === "unit" ? selection.id : null}
                    onSelect={(id) => setSelection({ kind: "unit", id })} />}
                  {tab === "routing" && <RoutingPanel snap={snap} />}
                  {tab === "kpis" && <Suspense fallback={<p className="empty">Loading charts…</p>}><KpiCharts kpis={snap.kpis} history={history} /></Suspense>}
                  {tab === "signals" && <SignalTimings />}
                </div>
              </aside>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
