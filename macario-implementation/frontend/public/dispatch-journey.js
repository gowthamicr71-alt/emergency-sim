(() => {
  "use strict";

  const menuButton = document.querySelector(".menu-toggle");
  const navigation = document.querySelector("#site-nav");

  if (menuButton && navigation) {
    const closeMenu = () => {
      menuButton.setAttribute("aria-expanded", "false");
      menuButton.setAttribute("aria-label", "Open navigation");
      navigation.classList.remove("is-open");
    };

    menuButton.addEventListener("click", () => {
      const expanded = menuButton.getAttribute("aria-expanded") !== "true";
      menuButton.setAttribute("aria-expanded", String(expanded));
      menuButton.setAttribute("aria-label", expanded ? "Close navigation" : "Open navigation");
      navigation.classList.toggle("is-open", expanded);
    });
    navigation.addEventListener("click", (event) => {
      if (event.target.closest("a")) closeMenu();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && navigation.classList.contains("is-open")) {
        closeMenu();
        menuButton.focus();
      }
    });
  }

  const chapters = [...document.querySelectorAll(".chapter[data-stage]")];
  const stageButtons = [...document.querySelectorAll("[data-stage-select]")];
  const stageLabel = document.querySelector("#scene-step-label");
  const stageTitle = document.querySelector("#scene-title");
  const stageDescription = document.querySelector("#scene-description");
  const stageKicker = document.querySelector("#scene-kicker");
  const stageLive = document.querySelector("#scene-live");
  const unitTag = document.querySelector("#scene-unit-tag");

  const stages = [
    {
      short: "Incident intake",
      title: "A report is placed on the map.",
      description: "Incident location and severity start the simulated response.",
      live: "Stage 1 of 4. Incident intake. An illustrative event is shown on the map.",
    },
    {
      short: "Unit assignment",
      title: "An example vehicle joins the run.",
      description: "The dispatch state shows an example response unit alongside the incident.",
      live: "Stage 2 of 4. Unit assignment. An illustrative vehicle joins the run.",
    },
    {
      short: "Route selection",
      title: "A study route connects the two points.",
      description: "The highlighted path is illustrative and does not provide a live ETA.",
      live: "Stage 3 of 4. Route selection. An illustrative route is highlighted.",
    },
    {
      short: "Run review",
      title: "The simulation is ready for review.",
      description: "Compare run-level choices in the dashboard; this page shows no field-service result.",
      live: "Stage 4 of 4. Run review. Simulation results are not field-service outcomes.",
    },
  ];

  let activeStage = 0;
  let maps = [];
  let localGraph = null;

  function updateStage(index, announce = false) {
    const next = Number(index);
    if (!Number.isInteger(next) || next < 0 || next >= stages.length) return;
    activeStage = next;

    chapters.forEach((chapter) => {
      const active = Number(chapter.dataset.stage) === next;
      chapter.classList.toggle("is-active", active);
      const button = chapter.querySelector("[data-stage-select]");
      if (button) button.setAttribute("aria-pressed", String(active));
    });

    stageButtons.forEach((button) => {
      const active = Number(button.dataset.stageSelect) === next;
      button.setAttribute("aria-pressed", String(active));
    });

    const detail = stages[next];
    if (stageLabel) stageLabel.textContent = `${String(next + 1).padStart(2, "0")} / 04`;
    if (stageKicker) stageKicker.textContent = `${String(next + 1).padStart(2, "0")} / ${detail.short}`;
    if (stageTitle) stageTitle.textContent = detail.title;
    if (stageDescription) stageDescription.textContent = detail.description;
    if (stageLive && announce) stageLive.textContent = detail.live;
    if (unitTag) unitTag.hidden = next === 0;

    maps.forEach((mapRecord) => mapRecord.setStage(next));
  }

  stageButtons.forEach((button) => {
    button.addEventListener("click", () => updateStage(button.dataset.stageSelect, true));
  });

  chapters.forEach((chapter, chapterIndex) => {
    const button = chapter.querySelector(".chapter-select");
    if (!button) return;
    button.addEventListener("focus", () => updateStage(chapterIndex, true));
    button.addEventListener("keydown", (event) => {
      if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(event.key)) return;
      event.preventDefault();
      const targetIndex = event.key === "Home" ? 0 : event.key === "End" ? chapters.length - 1 : Math.max(0, Math.min(chapters.length - 1, chapterIndex + (event.key === "ArrowDown" ? 1 : -1)));
      const targetButton = chapters[targetIndex]?.querySelector(".chapter-select");
      targetButton?.focus();
      targetButton?.click();
    });
  });

  if ("IntersectionObserver" in window && chapters.length && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    const stageObserver = new IntersectionObserver((entries) => {
      const visible = entries
        .filter((entry) => entry.isIntersecting)
        .sort((a, b) => b.intersectionRatio - a.intersectionRatio)[0];
      if (visible) updateStage(visible.target.dataset.stage);
    }, { rootMargin: "-36% 0px -42% 0px", threshold: [0, 0.1, 0.25, 0.45, 0.7] });
    chapters.forEach((chapter) => stageObserver.observe(chapter));
  }

  function coordinateBounds(collection) {
    const points = [];
    const visit = (coordinates) => {
      if (!Array.isArray(coordinates)) return;
      if (coordinates.length >= 2 && typeof coordinates[0] === "number" && typeof coordinates[1] === "number") {
        points.push(coordinates);
        return;
      }
      coordinates.forEach(visit);
    };
    collection?.features?.forEach((feature) => visit(feature.geometry?.coordinates));
    const longitudes = points.map((point) => point[0]);
    const latitudes = points.map((point) => point[1]);
    return {
      minLon: Math.min(...longitudes, 77.575),
      maxLon: Math.max(...longitudes, 77.601),
      minLat: Math.min(...latitudes, 12.915),
      maxLat: Math.max(...latitudes, 12.946),
    };
  }

  const incidentPoint = [12.9375, 77.6005];
  const unitPoint = [12.9255, 77.59];
  const stationPoint = [12.9301, 77.5838];
  const routePoints = [unitPoint, [12.9265, 77.588], [12.9282, 77.5874], stationPoint, [12.9322, 77.5888], [12.9344, 77.593], incidentPoint];

  function projectGeoPoint(point, bounds, width, height, pad) {
    const [lon, lat] = point;
    const rangeX = Math.max(0.001, bounds.maxLon - bounds.minLon);
    const rangeY = Math.max(0.001, bounds.maxLat - bounds.minLat);
    return [
      pad + ((lon - bounds.minLon) / rangeX) * (width - pad * 2),
      height - pad - ((lat - bounds.minLat) / rangeY) * (height - pad * 2),
    ];
  }

  function paintFallback(canvas, collection, stage) {
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const ratio = Math.min(window.devicePixelRatio || 1, 2);
    const width = Math.max(1, Math.round(rect.width * ratio));
    const height = Math.max(1, Math.round(rect.height * ratio));
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    const context = canvas.getContext("2d");
    if (!context) return;
    context.clearRect(0, 0, width, height);
    context.fillStyle = "#e7e8df";
    context.fillRect(0, 0, width, height);
    const bounds = coordinateBounds(collection);
    const padding = 24 * ratio;
    const drawLine = (coordinates, color, lineWidth, dash = []) => {
      if (!Array.isArray(coordinates) || coordinates.length < 2) return;
      context.beginPath();
      coordinates.forEach((point, index) => {
        const [x, y] = projectGeoPoint(point, bounds, width, height, padding);
        if (index === 0) context.moveTo(x, y);
        else context.lineTo(x, y);
      });
      context.strokeStyle = color;
      context.lineWidth = lineWidth * ratio;
      context.lineCap = "round";
      context.lineJoin = "round";
      context.setLineDash(dash.map((value) => value * ratio));
      context.stroke();
    };
    context.setLineDash([]);
    collection?.features?.forEach((feature) => {
      const coordinates = feature.geometry?.coordinates;
      if (feature.geometry?.type === "LineString") drawLine(coordinates, "#97a49d", 2.1);
      if (feature.geometry?.type === "MultiLineString") coordinates.forEach((line) => drawLine(line, "#97a49d", 2.1));
    });
    if (stage >= 2) drawLine(routePoints.map(([lat, lon]) => [lon, lat]), "#0b9aa8", 4, [9, 7]);

    const marker = (point, fill, mark, border) => {
      const [x, y] = projectGeoPoint([point[1], point[0]], bounds, width, height, padding);
      context.beginPath();
      context.arc(x, y, 10 * ratio, 0, Math.PI * 2);
      context.fillStyle = fill;
      context.fill();
      context.lineWidth = 3 * ratio;
      context.strokeStyle = border;
      context.stroke();
      context.fillStyle = "#ffffff";
      context.font = `500 ${13 * ratio}px monospace`;
      context.textAlign = "center";
      context.textBaseline = "middle";
      context.fillText(mark, x, y + 0.5 * ratio);
    };
    if (stage >= 1) marker(unitPoint, "#142b32", "A", "#ffffff");
    if (stage >= 1) marker(stationPoint, "#172d32", "H", "#ffffff");
    marker(incidentPoint, "#e77862", "!", "#ffffff");
  }

  function markerIcon(mark, kind) {
    return L.divIcon({
      className: "response-marker",
      html: `<span class="marker-core ${kind}" aria-hidden="true">${mark}</span>`,
      iconSize: [24, 24],
      iconAnchor: [12, 12],
    });
  }

  function mountMaps(collection) {
    const mapHosts = ["hero-map", "story-map"]
      .map((id) => document.getElementById(id))
      .filter(Boolean);
    const bounds = L.geoJSON(collection).getBounds();

    mapHosts.forEach((host) => {
      const fallbackCanvas = host.parentElement.querySelector(".fallback-network");
      const map = L.map(host, {
        center: [12.9301, 77.588],
        zoom: 14,
        minZoom: 12,
        maxZoom: 18,
        scrollWheelZoom: false,
        zoomControl: true,
        preferCanvas: true,
        attributionControl: true,
      });
      L.control.zoom({ position: "topright" }).addTo(map);
      const base = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a>',
      }).addTo(map);
      base.on("tileerror", () => {
        host.setAttribute("data-tiles-unavailable", "true");
      });

      const graphLayer = L.geoJSON(collection, {
        style: { color: "#596e71", weight: 2, opacity: 0.76, dashArray: "5 5", lineCap: "round" },
        onEachFeature: (feature, layer) => {
          layer.bindTooltip(`Synthetic study road segment · ${feature.properties?.data_status || "study data"}`, { sticky: true });
        },
      }).addTo(map);
      if (bounds.isValid()) map.fitBounds(bounds.pad(0.11), { maxZoom: 14 });

      const incident = L.marker(incidentPoint, { icon: markerIcon("!", "alert"), title: "Illustrative emergency incident" })
        .bindTooltip("Illustrative incident · not a live emergency call");
      const unit = L.marker(unitPoint, { icon: markerIcon("A", "unit"), title: "Example response vehicle" })
        .bindTooltip("Illustrative vehicle · not a live response unit");
      const station = L.marker(stationPoint, { icon: markerIcon("H", "station"), title: "Example station location" })
        .bindTooltip("Illustrative station location from the project study data");
      const route = L.polyline(routePoints, { color: "#0b9aa8", weight: 4, opacity: 0.95, dashArray: "9 7", lineCap: "round" })
        .bindTooltip("Illustrative route · no live ETA");

      function setStage(stage) {
        const selected = Number(stage);
        [incident, unit, station, route].forEach((layer) => {
          if (map.hasLayer(layer)) map.removeLayer(layer);
        });
        incident.addTo(map);
        if (selected >= 1) {
          unit.addTo(map);
          station.addTo(map);
        }
        if (selected >= 2) route.addTo(map);
        if (selected >= 2) map.fitBounds(route.getBounds().pad(0.45), { maxZoom: 15, animate: !window.matchMedia("(prefers-reduced-motion: reduce)").matches });
        else if (bounds.isValid()) map.fitBounds(bounds.pad(0.11), { maxZoom: 14, animate: false });
        paintFallback(fallbackCanvas, collection, selected);
      }

      maps.push({ map, setStage });
      setStage(activeStage);
      map.whenReady(() => map.invalidateSize({ animate: false }));
    });
  }

  function mountFallbackMaps(collection) {
    document.querySelectorAll(".fallback-network").forEach((canvas) => paintFallback(canvas, collection, activeStage));
    document.querySelectorAll(".map-view").forEach((host) => {
      host.setAttribute("data-map-fallback", "true");
      host.setAttribute("aria-label", "Local synthetic study road graph in Bengaluru with illustrative response layers. OpenStreetMap base tiles are unavailable.");
    });
  }

  fetch("./data/platform-road-graph.geojson", { cache: "force-cache" })
    .then((response) => {
      if (!response.ok) throw new Error(`Study-graph request failed: ${response.status}`);
      return response.json();
    })
    .then((collection) => {
      localGraph = collection;
      if (window.L) mountMaps(collection);
      else mountFallbackMaps(collection);
    })
    .catch(() => {
      document.querySelectorAll(".fallback-network").forEach((canvas) => paintFallback(canvas, null, activeStage));
      document.querySelectorAll(".map-view").forEach((host) => {
        host.setAttribute("data-map-fallback", "true");
        host.setAttribute("aria-label", "OpenStreetMap tile preview unavailable. This walkthrough still describes the four simulation stages.");
      });
    });

  window.addEventListener("resize", () => {
    maps.forEach(({ map }) => map.invalidateSize({ animate: false }));
    if (localGraph) document.querySelectorAll(".fallback-network").forEach((canvas) => paintFallback(canvas, localGraph, activeStage));
  }, { passive: true });

  updateStage(0);
})();
