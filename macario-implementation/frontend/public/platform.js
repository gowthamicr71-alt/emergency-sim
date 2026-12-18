const menuButton = document.querySelector(".menu-toggle");
const nav = document.querySelector("#main-nav");

if (menuButton && nav) {
  menuButton.addEventListener("click", () => {
    const expanded = menuButton.getAttribute("aria-expanded") !== "true";
    menuButton.setAttribute("aria-expanded", String(expanded));
    menuButton.setAttribute("aria-label", expanded ? "Close navigation" : "Open navigation");
    nav.classList.toggle("is-open", expanded);
  });
  nav.addEventListener("click", (event) => {
    if (event.target instanceof HTMLAnchorElement) {
      menuButton.setAttribute("aria-expanded", "false");
      menuButton.setAttribute("aria-label", "Open navigation");
      nav.classList.remove("is-open");
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && nav.classList.contains("is-open")) {
      menuButton.setAttribute("aria-expanded", "false");
      menuButton.setAttribute("aria-label", "Open navigation");
      nav.classList.remove("is-open");
      menuButton.focus();
    }
  });
}

const mapElement = document.querySelector("#city-map");
const fallback = document.querySelector("#map-fallback");
if (mapElement && window.L) {
  const map = L.map(mapElement, {
    center: [12.9301, 77.586],
    zoom: 14,
    minZoom: 11,
    maxZoom: 18,
    scrollWheelZoom: false,
    zoomControl: false,
    preferCanvas: true,
  });
  L.control.zoom({ position: "topright" }).addTo(map);

  const base = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>',
  });
  base.addTo(map);
  base.once("load", () => {
    if (fallback) fallback.style.display = "none";
    map.invalidateSize();
  });
  base.on("tileerror", () => {
    if (fallback) fallback.style.display = "grid";
  });

  const studyStyle = {
    color: "#50696a",
    weight: 2.1,
    opacity: 0.82,
    dashArray: "5 5",
    lineCap: "round",
  };
  fetch("/data/platform-road-graph.geojson")
    .then((response) => {
      if (!response.ok) throw new Error(`Road graph request failed (${response.status})`);
      return response.json();
    })
    .then((geojson) => {
      const studyGraph = L.geoJSON(geojson, {
        style: studyStyle,
        onEachFeature: (feature, layer) => {
          const status = feature.properties?.data_status || "study data";
          layer.bindTooltip(`Synthetic road-graph segment · ${status}`, { sticky: true });
        },
      }).addTo(map);
      map.fitBounds(studyGraph.getBounds().pad(0.1), { maxZoom: 14 });
    })
    .catch(() => {
      const note = document.createElement("span");
      note.className = "map-load-note";
      note.textContent = "Study-graph overlay unavailable";
      mapElement.append(note);
    });

  const stationIcon = L.divIcon({
    className: "site-marker station-marker",
    html: '<span aria-hidden="true">H</span>',
    iconSize: [24, 24],
    iconAnchor: [12, 12],
  });
  const incidentIcon = L.divIcon({
    className: "site-marker incident-marker",
    html: '<span aria-hidden="true">!</span>',
    iconSize: [26, 26],
    iconAnchor: [13, 13],
  });
  const unitIcon = L.divIcon({
    className: "site-marker unit-marker",
    html: '<span aria-hidden="true">A</span>',
    iconSize: [25, 25],
    iconAnchor: [12, 12],
  });

  // Sample coordinates mirror the project dataset; all three point layers are explicitly examples.
  const exampleHospital = [12.9301, 77.5838];
  const exampleIncident = [12.9375, 77.6005];
  const exampleUnit = [12.9255, 77.5900];
  L.marker(exampleHospital, { icon: stationIcon, title: "Illustrative example station" })
    .bindTooltip("Example hospital station · illustrative study data")
    .addTo(map);
  L.marker(exampleIncident, { icon: incidentIcon, title: "Illustrative simulated incident" })
    .bindTooltip("Example incident marker · not a live emergency call")
    .addTo(map);
  L.marker(exampleUnit, { icon: unitIcon, title: "Illustrative simulated ambulance" })
    .bindTooltip("Example ambulance position · not a live vehicle")
    .addTo(map);

  const exampleRoute = L.polyline(
    [exampleUnit, [12.9265, 77.5880], [12.9282, 77.5874], exampleHospital, [12.9322, 77.5888], [12.9344, 77.5930], exampleIncident],
    { color: "#159daa", weight: 4, opacity: 0.9, dashArray: "8 7", lineCap: "round" },
  ).bindTooltip("Illustrative route · not a live dispatch route").addTo(map);
  map.fitBounds(exampleRoute.getBounds().pad(0.65), { maxZoom: 14 });
  window.addEventListener("resize", () => map.invalidateSize());
} else if (fallback) {
  fallback.style.zIndex = "2";
  fallback.style.display = "grid";
}
