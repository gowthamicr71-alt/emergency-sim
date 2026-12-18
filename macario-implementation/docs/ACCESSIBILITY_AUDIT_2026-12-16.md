# Accessibility audit — 2026-12-16

What was checked: the running frontend (Vite dev server, port 5173) with the Ryan engine backend (port 8000), in the
Claude desktop app's built-in Chromium browser at a 1440×900 viewport. Copy checked:
`C:\dispatch\CAPSTONE-PROJECT\macario-implementation\frontend`, after the 2026-12-16 redesign.
Reviewer: one automated pass plus one manual keyboard pass. No screen reader (NVDA, JAWS, VoiceOver) was used, so
spoken output is inferred from the DOM and accessibility tree, not heard.

Labels used below: **Browser-verified** = checked in the running app; **Implemented** = code changed but only
checked by reading it.

## 1. Contrast

### Method
1. **Computed colours (every text node).** A script walked every visible text node and blended semi-transparent
   backgrounds up the parent chain. It worked out the WCAG 2.x ratio and compared it with 4.5:1, or 3:1 for large
   text. It ran on the Live page with each of the four operations tabs open, and on the Results page.
2. **Rendered pixels.** Screenshot crops containing only the label text were decoded with a small PNG reader
   (`png_contrast.py`, kept in the session scratch folder). The background was the crop's most common colour, and
   the text colour was the pixel with the highest contrast against it. Anti-aliasing makes this a lower bound for
   thin text.

### Results (Browser-verified)
| Check | Elements | Below threshold | Lowest ratio |
|---|---|---|---|
| Live page, Fleet tab | 282 | 0 | 5.58:1 (`--text-3` labels on raised panels) |
| Live page, Dispatch & routes tab | 248 | 0 | 5.58:1 |
| Live page, KPIs tab | 260 | 0 | 5.58:1 |
| Live page, Signal timings tab | 2,811 | 0 | 5.58:1 |
| Results page (empty state) | 21 | 0 | 5.58:1 |

The Results run first showed the "Live" and "Results" buttons at 1.56:1 and 1:1. A screenshot showed this was
mid-transition (the 120 ms colour transition), not the settled state. A re-run after the transition found 0 failures.

Rendered-pixel spot checks (label-only crops):

| Text | Rendered background → text | Ratio |
|---|---|---|
| KPI label "ACTIVE INCIDENTS" (`--text-3` on `--surface-2`) | (43,38,35) → (155,150,147) | 5.11:1 |
| Brand subtitle (`--text-3` on `--bg`) | (24,19,16) → (144,139,136) | 5.47:1 |
| Queue card metadata (`--text-2` on `--surface`) | (32,27,23) → (173,168,164) | 7.24:1 |
| Map legend label (`--text-2` on legend panel over the map) | (28,23,19) → (179,174,171) | 8.09:1 |
| "RUNNING" badge (`--ok` on tinted badge) | (19,20,14) → (143,175,154) | 7.73:1 |

### Fixed
- **Map attribution** ("Leaflet | © OpenStreetMap contributors"): Leaflet's default blue link on a white box measured
  **3.17:1**. It is now restyled to `--text` on a dark translucent box and measures 12.65:1 on rendered pixels.
  *Browser-verified.*

### Note
- `.chip-count` uses `opacity: .85`. The blended ratios are still 9.45:1 or higher.

## 2. Keyboard and focus

### Results (Browser-verified)
- **Tab order.** Thirty presses from the top of the page, in order: Results → Pause → Speed → Strategy → Map click
  radios → Incident type → Severity → queue sort → five queue filter chips → incident cards (one stop each) → map.
  The order follows the visual order.
- **Focus ring.** All 30 stops matched `:focus-visible` with a 1.6 px solid `--focus` (#f6e668) outline. None was
  missing.
- **Skip link.** The existing "Skip to content" link at the top still works.
- **Operations tabs.** These are `role=tablist` with arrow-key handling (unchanged; `onTabKey`).

### Fixed
1. **Map markers trapped keyboard users (high).**
   - Every Leaflet marker is a tab stop, which is 32 with the default layers and hundreds with reference layers on.
     There was no way to skip past them.
   - Added a **"Skip map markers"** link as the first stop inside the map. It is visually hidden until focused, then
     appears over the map's top-left corner, and it jumps to an anchor just after the markers.
   - *Browser-verified:* Enter on the link moved focus to "End of map markers", and the next Tab went to "Layers".
2. **Markers could not be opened from the keyboard (high).**
   - Leaflet 1.9.4 only answers Enter on markers that have a popup.
   - Before the fix, pressing Enter on a focused station marker left the selection panel unchanged. Marker
     selection now also runs on Enter or Space (`activate()` in `MapView.jsx`), for facility, station, incident and
     unit markers.
   - *Browser-verified:* Enter on a focused station opened its details, and Space on a focused unit marker opened
     "Ambulance 1".
3. **Cluster bubbles had no accessible name (high).**
   - With Hospitals on there were 106 clusters. All were `role=button`, focusable, and had no name.
   - Each now contains visually hidden text, "N reference facilities here; press Enter to zoom in".
   - *Browser-verified:* 106 of 106 named, and Enter on a focused 49-facility cluster zoomed the map (106 → 186
     clusters on screen).

## 3. Names, roles and structure (Browser-verified)
- **Page.** `lang="en"`, one `<h1>`, and 14 landmark regions. These include header, main, `aside` "Incident queue",
  `aside` "Operations", and the map legend with `aria-label`.
- **Map markers.** 32 of 32 in the default view have a name (title text such as "Hospital A (illustrative) - 4th
  Block", "Ambulance 1 · Available"). Incident cards have full spoken names, for example "Incident 7, Fire, severity
  5 of 5, Unit …".
- **Map controls.** "Zoom in" / "Zoom out" (`role=button`), "Show all of Bengaluru" (Fit city), and the "Layers"
  `summary` are all named and reachable by Tab.
- **Layer toggles.** Real checkboxes wrapped in their `<label>`, with an ON/OFF word marked `aria-hidden`.
- **Tables.** The Fleet table has `<caption>Units by type</caption>` and `th scope="col"`.
- **Not a real problem.** The automated scan flagged 25 controls with no name. These are the 12 unit buttons in
  the collapsed "Available" list and the 13 layer checkboxes in the collapsed Layers panel. Chrome returns empty
  `innerText` for content inside a closed `<details>`. Their `textContent` and `<label>` give names ("Ambulance 1
  Available", "Emergency units"), and they are not reachable until the panel is opened.

## 4. Open items (not fixed; lower priority)
| Priority | Item | Why not fixed now |
|---|---|---|
| Medium | No screen-reader run (NVDA or VoiceOver). | Not installed in this session. Needs a manual check. |
| Medium | Live clock and KPI tiles change every tick. They are not `aria-live`, which is correct to avoid noise, but there is also no "announce new incident" channel. | Needs a design decision on what to announce. |
| Medium | Default facility markers have a name but no role description of "reference only". The details panel says it. | Would add length to every marker name. |
| Low | Layer checkbox names include the full long notes (for example the OpenCity signal note). | Accurate but verbose; could move the notes to `aria-describedby`. |
| Low | Recharts SVGs on the KPIs tab rely on the adjacent table and text for the values. | No chart-level description yet. |
| Low | Motion: a global `@media (prefers-reduced-motion: reduce)` rule turns off all animations and transitions (including the loading-dot pulse). There is no in-app switch for people who have not set the OS preference. | Acceptable for a demo. |

## 5. Files changed for this audit
- `frontend/src/styles.css`: map attribution colours; `.map-skip` visibility rules.
- `frontend/src/App.jsx`: "Skip map markers" link and `#after-map` target.
- `frontend/src/components/MapView.jsx`: `activate()` (Enter/Space selection) and `clusterIcon()` (named clusters).

Tests after these changes: Vitest `Tests  25 passed (25)` (2026-12-16 00:35, frontend copy above); `npm run build`
`✓ built in 2.37s`.
