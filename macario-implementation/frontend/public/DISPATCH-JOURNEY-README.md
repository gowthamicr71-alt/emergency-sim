# Dispatch Journey — standalone response-story page

This is a **new, standalone alternative** to the platform landing page. It does not replace or alter `platform.html`, `entrance.html`, the React dashboard, or the existing app configuration. The visual direction takes one useful idea from Rasa Mantle—the reader follows a numbered product story—and translates it into an original emergency-dispatch walkthrough. No Rasa copy, image, code, brand asset or signature transition is used.

## Preview

Start the existing Vite frontend and open:

```text
http://localhost:5173/dispatch-journey.html
```

You can also open `public/dispatch-journey.html` directly in a browser to see the page styling and story layout. For the complete synthetic road overlay, OpenStreetMap tiles and working dashboard links, use the Vite URL above; browsers restrict local-file access to the project GeoJSON.

The page's “Explore the Platform” and “Open the Simulator” links point to `/`, the existing dashboard. This new page does not change the site's default route.

## Files added

- `dispatch-journey.html` — semantic standalone page; hero, city-map UI, numbered response chapters, method/data disclosures and dashboard CTAs.
- `dispatch-journey.css` — its scoped design system, responsive layouts, interaction states and reduced-motion rules.
- `dispatch-journey.js` — navigation behavior, map layers and accessible stage controls.
- `DISPATCH-JOURNEY-README.md` — this documentation.
- `dispatch-journey-reference-notes.txt` — short reference-source memo.

The page consumes the existing additional project copy at `data/platform-road-graph.geojson`. It does not copy, rewrite or mutate that file.

## Design and story

The page uses the supplied headline and action labels, then moves into one four-part sequence: receive an incident, assign a unit, trace an illustrative route, and review the simulation. On desktop, native page scrolling activates the chapter currently being read and updates one continuous map scene. Readers may also jump between stages with the numbered controls. No smooth-scroll library or wheel capture is used. Small screens retain direct stage controls and use a normal document flow rather than the desktop's sticky scene.

The visual system is derived from the prior project page, not from Rasa's branding: deep navy, warm mineral paper, a cyan response accent, restrained coral for the emergency marker; Sora display type, DM Sans body type and DM Mono for concise interface labels. Hover, pressed and keyboard-focus states are supplied. Reduced-motion settings disable entry/transition motion and suppress scroll-driven chapter tracking.

## Map, data and limitations

- Leaflet 1.9.4 loads the OpenStreetMap street tiles for Bengaluru; attribution is included on each map.
- The local road overlay is the project's synthetic study graph, shown with a dashed style and identified as synthetic in the UI and disclosures.
- The incident ID, unit symbol, example station marker and connecting path are illustrative. They do not represent a live emergency call, operational vehicle, verified station, dispatch route or service outcome.
- The highlighted path has no claimed real-world ETA or field outcome. The page makes no claim that the documented ML integration is enabled in the current dashboard path.
- The browser needs an internet connection for Google Fonts, the Leaflet CDN and OpenStreetMap tiles. The local synthetic GeoJSON can also be projected to the canvas fallback; without the GeoJSON, the stage copy remains available.
- The map is illustrative product UI, not a source of emergency-service directions. Do not use it for operational response.

## Development and validation

The page avoids a production build to keep any existing build outputs untouched. Its script is independently syntax-checkable with:

```powershell
node --check .\public\dispatch-journey.js
```

The standalone route can be served by the existing Vite development server. Browser review should check the hero, each of the four story stages, the mobile menu, both mobile and desktop layouts, keyboard focus, reduced-motion mode, network/tile fallback and the accuracy of the map/data disclosures. Page-relative URLs (`./dispatch-journey.css`, `./dispatch-journey.js` and `./data/platform-road-graph.geojson`) support both the Vite route and direct HTML opening; browser security may block the local GeoJSON when using `file://`.

## Rasa Mantle reference

The public reference at <https://rasa.com/mantle> presents a scroll-led explanation organized into numbered stages. This implementation borrows only the high-level storytelling principle—one story unfolds as the reader proceeds. Its copy, map, interface, palette, assets, and interactions have been designed for this project. See the separate reference note for a compact source memo.
