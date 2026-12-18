export interface WorkTile {
  id: string;
  title: string;
  category: string;
  year: string;
  metric: string;
  image: string;
  alt: string;
  summary: string;
  colSpan: string;
  speed: number;
}

export interface ModuleCase {
  id: string;
  name: string;
  category: string;
  year: string;
  owner: string;
  description: string;
}

export interface ServiceRow {
  index: string;
  title: string;
  description: string;
  tags: string[];
}

export const BENGALURU_COORDS = {
  lat: 12.9716,
  lon: 77.5946,
  label: "BENGALURU, KARNATAKA — 12.97°N 77.59°E",
} as const;

export const WORK_TILES: WorkTile[] = [
  {
    id: "live-dispatch",
    title: "Control Centre",
    category: "LIVE OPERATIONS",
    year: "2026",
    metric: "18 UNITS · 9 STATIONS",
    image: "/media/work/work-live-dispatch.png",
    alt: "Emergency Dispatch Control Centre live React and Leaflet dashboard showing Bengaluru map, active incidents, and fleet panel",
    summary:
      "Real-time WebSocket operational interface rendering 18 emergency units across 9 stations over Bengaluru's OpenStreetMap road network.",
    colSpan: "md:col-span-5",
    speed: -34,
  },
  {
    id: "city-graph",
    title: "Bengaluru Graph",
    category: "ROAD TOPOLOGY",
    year: "2026",
    metric: "199,287 NODES · 496,809 EDGES",
    image: "/media/work/work-city-graph.png",
    alt: "Full Bengaluru OpenStreetMap drivable road network with active emergency routes and station clusters",
    summary:
      "Strongly connected drivable OpenStreetMap graph of Bengaluru with custom time-dependent edge weights and ALT landmark indexing.",
    colSpan: "md:col-span-4",
    speed: 22,
  },
  {
    id: "astar-route",
    title: "A* & ALT Routing",
    category: "PATHFINDING",
    year: "2026",
    metric: "12 LANDMARKS · 0S DELTA",
    image: "/media/work/work-astar-route.jpg",
    alt: "Live A* emergency vehicle path drawn across Bengaluru road network with ETA readout",
    summary:
      "Admissible haversine A* and 12-landmark ALT routing verified exact against Dijkstra across 150 city origin-destination pairs.",
    colSpan: "md:col-span-3",
    speed: -26,
  },
  {
    id: "signal-fsm",
    title: "Signal FSM",
    category: "DIGITAL SYSTEMS",
    year: "2026",
    metric: "MOORE FSM · GREEN CORRIDOR",
    image: "/media/work/work-signal-fsm.jpg",
    alt: "Bengaluru signal timings panel and confirmed Navrang Theatre Junction marker on the simulation map",
    summary:
      "Moore finite-state machine junctions cycling RED → GREEN → AMBER with 300 m emergency green-corridor override preemption.",
    colSpan: "md:col-span-3",
    speed: 30,
  },
  {
    id: "facilities-gis",
    title: "GIS Facilities",
    category: "SPATIAL DATA",
    year: "2026",
    metric: "1,119 HOSPITALS · 142 POLICE · 22 FIRE",
    image: "/media/work/work-facilities-gis.jpg",
    alt: "Clustered OSM hospital, police, and fire reference layers alongside active simulation units",
    summary:
      "Multi-layer spatial reference catalog combining operational dispatch stations with clustered OpenStreetMap emergency facilities.",
    colSpan: "md:col-span-5",
    speed: -18,
  },
  {
    id: "kpi-analytics",
    title: "Strategy KPIs",
    category: "POSTGRESQL · RECHARTS",
    year: "2026",
    metric: "NAIVE VS SMART · 6 & 25 / HR",
    image: "/media/work/work-kpi-analytics.png",
    alt: "Results analytics view comparing naive and smart dispatch strategies across response time, p90, and utilisation",
    summary:
      "PostgreSQL-backed experiment comparison contrasting first-come-first-served naive dispatch against severity-heap Hungarian assignment.",
    colSpan: "md:col-span-4",
    speed: 26,
  },
  {
    id: "unit-lifecycle",
    title: "Unit Telemetry",
    category: "SIMULATION ENGINE",
    year: "2026",
    metric: "IDLE → EN ROUTE → ON SCENE → RETURN",
    image: "/media/work/work-unit-lifecycle.png",
    alt: "Moving emergency unit telemetry with live countdown ETA and route tracking",
    summary:
      "Encapsulated OOP vehicle state machine enforcing legal status transitions and dynamic mid-route re-planning when traffic jams trigger.",
    colSpan: "md:col-span-6",
    speed: -22,
  },
  {
    id: "eta-corridor",
    title: "ML ETA Correction",
    category: "GRADIENT BOOSTING",
    year: "2026",
    metric: "ACTUAL − A* RESIDUAL",
    image: "/media/work/work-eta-corridor.png",
    alt: "Route and predicted ETA display from simulator lifecycle verification",
    summary:
      "Residual ML pipeline predicting signal delays and evolving rush-hour congestion on top of baseline A* travel times.",
    colSpan: "md:col-span-6",
    speed: 18,
  },
];

export const CASE_SEQUENCE: ModuleCase[] = [
  {
    id: "01",
    name: "Pathfinder",
    category: "A* · ALT · ROAD GRAPH",
    year: "RYAN — ENGINE",
    owner: "199,287 NODES",
    description:
      "Admissible A* and 12-landmark ALT search across Bengaluru's strongly connected OpenStreetMap graph, dynamically re-routing around sudden congestion.",
  },
  {
    id: "02",
    name: "Hungarian",
    category: "SEVERITY QUEUE · DISPATCH",
    year: "RYAN — STRATEGY",
    owner: "O(N³) OPTIMAL",
    description:
      "Prioritizes high-severity emergencies first, then solves linear sum assignment across eligible idle ambulances, fire engines, and patrol cars.",
  },
  {
    id: "03",
    name: "Corridor",
    category: "MOORE FSM · TRAFFIC",
    year: "MACARIO — API & UI",
    owner: "300M PREEMPT",
    description:
      "Half-cosine rush-hour curves, Poisson road jams, and finite-state traffic signals held GREEN ahead of en-route units via FastAPI WebSockets.",
  },
  {
    id: "04",
    name: "Telemetry",
    category: "POSTGRESQL · ML ETA",
    year: "GOWTHAMI — DATA",
    owner: "3NF + HOTSPOTS",
    description:
      "Poisson incident generation, 8-table normalized PostgreSQL schema with triggers, DBSCAN/KMeans hotspots, and residual ETA correction.",
  },
];

export const SERVICES_LIST: ServiceRow[] = [
  {
    index: "01",
    title: "Road Graph & Routing",
    description:
      "City-scale OpenStreetMap drivable graph (199,287 junctions, 496,809 edges) routed with Dijkstra, admissible haversine A*, and 12-landmark ALT acceleration.",
    tags: ["OSMnx", "Dijkstra", "A*", "ALT Landmarks", "Re-routing"],
  },
  {
    index: "02",
    title: "Traffic & Signal FSM",
    description:
      "Time-of-day half-cosine rush-hour curves, interactive road jams, and Moore finite-state traffic signals with 300 m green-corridor preemption.",
    tags: ["TrafficModel", "Moore FSM", "Green Corridor", "GIS", "OpenCity"],
  },
  {
    index: "03",
    title: "Live API & Dashboard",
    description:
      "Thread-safe FastAPI REST + WebSocket snapshot streaming at 1 Hz to an accessible React and Leaflet operator console with multi-layer controls.",
    tags: ["FastAPI", "WebSocket", "React", "Leaflet", "Recharts"],
  },
  {
    index: "04",
    title: "Database, ML & Analytics",
    description:
      "Normalized PostgreSQL event logging, Poisson incident streams, residual Gradient Boosting ETA prediction, and KMeans/DBSCAN hotspot clustering.",
    tags: ["PostgreSQL", "SQLAlchemy", "Poisson", "Gradient Boosting", "DBSCAN"],
  },
];
