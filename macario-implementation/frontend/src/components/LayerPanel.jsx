// LayerPanel — show or hide each map layer, grouped by purpose. Each layer states what it is and where
// its data comes from, and shows an ON/OFF badge next to its checkbox so the state is not only colour.
export const LAYER_GROUPS = [
  {
    id: "core", title: "Core", note: "Live simulation and fixed infrastructure",
    layers: [
      { id: "units", label: "Emergency units", note: "Live positions from Ryan's engine" },
      { id: "incidents", label: "Incidents", note: "Live incidents; size and number show severity" },
      { id: "stations", label: "Stations", note: "Dispatch bases the engine loaded: 9 illustrative stations, or the city-wide fleet of OpenStreetMap police, fire and hospital sites (1 unit each, a simulation assumption)" },
    ],
  },
  {
    id: "traffic", title: "Traffic", note: "Road conditions from Ryan's traffic model and map data",
    layers: [
      { id: "routes", label: "Unit routes", note: "Ryan's fastest route for each unit en route" },
      { id: "congestion", label: "Congestion", note: "Roads with a live jam in Ryan's traffic model" },
      { id: "signals", label: "Traffic signals", note: "OpenStreetMap locations; signal timing is not simulated" },
      { id: "signal_plans", label: "Signal plan junctions", note: "OpenCity timing tables; only junctions whose geocode was confirmed against the PDF are placed" },
      { id: "roads", label: "Road network", note: "Ryan's city road graph (OpenStreetMap), the network routes use; display only" },
    ],
  },
  {
    id: "analysis", title: "Analysis", note: "Derived from completed incidents",
    layers: [
      { id: "hotspots", label: "Hotspots", note: "K-Means and DBSCAN clusters of closed incidents" },
    ],
  },
  {
    id: "reference", title: "Reference", note: "City-wide reference data. Not operational stations and not dispatch bases",
    layers: [
      { id: "facility_hospital", label: "Hospitals", note: "OpenStreetMap amenity=hospital; includes clinics and pharmacies tagged this way" },
      { id: "facility_police", label: "Police stations", note: "OpenStreetMap amenity=police; OSM coverage is incomplete" },
      { id: "facility_fire", label: "Fire stations", note: "OpenStreetMap amenity=fire_station; OSM coverage is incomplete" },
    ],
  },
  {
    id: "later", title: "Not available", note: "Shown for transparency; no verified data yet",
    layers: [
      { id: "construction", label: "Construction zones", note: "No located sites: news reports lack verified coordinates" },
    ],
  },
];

export const LAYERS = LAYER_GROUPS.flatMap((g) => g.layers);

export default function LayerPanel({ layers, setLayers, counts }) {
  const toggle = (id) => setLayers({ ...layers, [id]: !layers[id] });
  return (
    <details className="layer-panel">
      <summary>Layers</summary>
      <fieldset>
        <legend className="sr-only">Map layers</legend>
        {LAYER_GROUPS.map((g) => (
          <section key={g.id} className="layer-group" aria-labelledby={`layers-${g.id}`}>
            <h3 id={`layers-${g.id}`} className="layer-group-title">{g.title}</h3>
            <p className="layer-note">{g.note}</p>
            <ul>
              {g.layers.map((l) => {
                const unavailable = l.id === "construction";
                const on = !!layers[l.id] && !unavailable;
                return (
                  <li key={l.id}>
                    <label>
                      <input type="checkbox" checked={on} onChange={() => toggle(l.id)} disabled={unavailable} />
                      <span>{l.label}</span>
                      {counts && counts[l.id] !== undefined && <span className="chip-count">{counts[l.id]}</span>}
                      <span className={`onoff ${on ? "is-on" : "is-off"}`} aria-hidden="true">
                        {unavailable ? "N/A" : on ? "ON" : "OFF"}
                      </span>
                    </label>
                    <span className="layer-note">{l.note}</span>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </fieldset>
    </details>
  );
}
