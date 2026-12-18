# Dispatch Journey — design record

## Design read

- **Artifact:** standalone emergency-dispatch simulator landing page.
- **Audience:** people evaluating the capstone platform and its current simulation workflow.
- **Direction:** original editorial product story with a city map as the real interface; numbered stages guide one simulated response.
- **Mode:** additional page; no changes to the selected `platform.html` or existing routes.
- **Variance:** 6/10 — restrained product UI with an editorial hierarchy rather than a generic feature grid.
- **Motion:** 3/10 — one hero entrance, quiet hover feedback, native-scroll chapter progression; reduced-motion users get direct controls.
- **Density:** 4/10 — one full hero, four concise narrative chapters, one data ledger and a single close.
- **Asset dependence:** 6/10 — Leaflet/OpenStreetMap plus the project's own synthetic graph is the product visual; no stock imagery stands in for the software.
- **Brand fidelity:** 5/10 — retain the established navy/cyan identity and the supplied hero copy; this is not a Rasa-branded reproduction.

## Positioning questions

- **Hero role:** name the project and show the map-first product interface. Viewing distance: laptop or phone. Temperature: precise and urgent, not alarmist. Capacity: short copy plus one contained map window.
- **Story role:** let one incident progress through four linked decisions. Viewing distance: laptop scrolling, with a mobile single-column fallback. Temperature: instructional and legible. Capacity: one chapter per stage plus a continuing map visual.
- **Method role:** qualify the map, sample markers and result scope. Viewing distance: close laptop/phone. Temperature: transparent. Capacity: five source rows.
- **Close role:** route to the actual dashboard. Viewing distance: laptop/phone. Temperature: direct. Capacity: one statement and one action.

## Tokens

- **Palette:** night `#0d171e`; secondary night `#14232b`; warm paper `#f1f2ed`; soft paper `#e7ebe6`; primary response cyan `#49d8e9`; coral `#e77862` only for the semantic alert marker.
- **Typography:** Sora for headings, DM Sans for body and controls, DM Mono for small data labels. Minimum prose size is 14–16px; small map controls are kept at readable sizes.
- **Spacing:** 8px base rhythm with 16/24/32/48/64/96px intervals; equal page edges use one centered 1360px max-width wrapper.
- **Shape:** mostly square product UI frames, modest 4px mark and 1px hairlines; no decorative card grid.
- **Motion:** `cubic-bezier(.2,.8,.2,1)` easing, 120–180ms interactions, one short hero entrance, no scroll-jacking, no timed tabs, and explicit reduced-motion fallback.

## Story and integrity

The page's four steps change the same map; a user may scroll or select a chapter. Stage state is not a fabricated ETA: the chosen example route is labeled illustrative and the study graph synthetic. The current project dashboard remains linked at `/`. This route is a separate standalone page, and every source, style and behavior file is additive.
