# Emergency Dispatch Simulator — entrance page

This directory contains an optional, standalone entrance page inspired by the *structure* of Rasa Mantle: a direct product-led introduction followed by a numbered walkthrough of one representative workflow. It does not reuse Rasa's copy, graphics, code, or distinctive visual treatment.

## Files added

- `entrance.html` — semantic page markup, metadata, original schematic map, product explanation, calls to action, and footer.
- `entrance.css` — page-local responsive styles, illustrations, motion, contrast states, and reduced-motion treatment.
- `entrance.js` — accessible mobile navigation, pause/resume for the illustrative map movement, and a sample clock.
- `ENTRANCE-PAGE-README.md` — this guide.

All four files are new. The existing application entry point, React dashboard, package configuration, and build setup were left untouched. In particular, this page is not wired to replace the project's current root page.

## Preview

Start the frontend's existing Vite development server as usual, then open:

`http://localhost:5173/entrance.html`

The simulator links point to `/`, the existing application entry. After a production build, Vite copies the public files to the built site root and the page can be opened as `/entrance.html`.

## Content and accuracy

The walkthrough reflects the project documentation: incident reporting with type and severity; fleet units (ambulance, fire engine, patrol car); road-graph routing; time-varying congestion and jams; optional signal corridor priority in the smart strategy; and review of a run and response-time outputs. The page explicitly identifies the map example and response figures as illustrative/simulated, not operational service data.

The hero map is an original schematic SVG, not a live map and not a feed from the simulator. Its clock, moving response marker, incident ID, ETA, and other display values are visual demonstration content. The page does not imply that this data is connected to a running engine. Use **Open the live simulator** to reach the actual dashboard.

The uploaded merged PDF was not readable by the available local text reader, so this first page draft is based on the checked-in architecture, integration, and interface-contract documentation. Further uploaded project material can inform later content updates.

## Accessibility and scope

The page includes a skip link, semantic landmarks and headings, descriptive labels for map illustrations, keyboard-operable mobile navigation, visible focus styles, a map-animation pause control, and reduced-motion handling. The colors and components are intentionally self-contained and do not change shared app CSS or dependencies.
