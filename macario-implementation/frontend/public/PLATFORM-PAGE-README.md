# Brief-aligned platform landing page

This is an additional standalone landing page based on the supplied **Website Design Brief — Emergency Response & Traffic Intelligence Platform**. It preserves the original entrance page; all page, styling, behavior, and preview-data files here are newly added.

## Preview

Start the existing Vite frontend and open `http://localhost:5173/platform.html`. The page CTA links to `/`, the pre-existing React dashboard. Nothing changes which page opens at `/`.

## New files

- `platform.html` — semantic, responsive platform landing page, required headline and CTA, map frame, capability summary, workflow, data notes, and footer.
- `platform.css` — original dark/navy, off-white, cyan and restrained coral design system; responsive and reduced-motion styles.
- `platform.js` — OpenStreetMap/Leaflet map, local study-graph overlay, explicitly illustrative incident/unit/station markers, and accessible mobile menu.
- `data/platform-road-graph.geojson` — a separately added copy of the project’s local road-graph data, used by the page overlay; the source file was not changed.
- `PLATFORM-PAGE-README.md` — this guide.

## Map and data disclosures

The map background uses OpenStreetMap street tiles centered on Bengaluru. Tile delivery needs an internet connection and includes the required OpenStreetMap attribution. A simple illustrated fallback is in the page markup if map resources are unavailable.

The local `roads.geojson` input is marked `data_status: synthetic`; the added copy is rendered with a dashed line style and described in the map legend as a **synthetic study graph**. The station coordinates come from the project’s illustrative dataset. The incident, unit and path on this landing-page map are examples, not live simulation events, locations, or dispatches. Nothing in the page represents operational emergency-service outcomes. The project’s base-map view and the study graph are deliberately distinguished.

The interface copy avoids stating that AI or machine learning currently controls dispatch. The checked-in integration notes say the ML feature is not yet enabled in the dashboard path, so the page describes the verified smart-strategy, routing, traffic, signal and simulation capabilities without making that unsupported claim.

## Source/reference

The requested hero copy and phrases “Explore the Platform” and “Discover How It Works” are incorporated. The longer uploaded brief ended after its hero-map requirements, so later page sections use facts already documented in the project architecture and dashboard sources.
