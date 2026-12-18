# Building the QGIS project (QGIS 3.x)

1. **New project.** *Project ▸ Properties ▸ CRS*: choose **EPSG:3857** (Web Mercator) for display.
   The data stays EPSG:4326.
2. **Basemap.** In the Browser panel, *XYZ Tiles ▸ OpenStreetMap* (add it if missing:
   `https://tile.openstreetmap.org/{z}/{x}/{y}.png`). Keep the © OpenStreetMap contributors credit
   on every exported figure.
3. **Add layers.** *Layer ▸ Add Layer ▸ Add Vector Layer*: `data/roads.geojson`,
   `data/stations.geojson`, `data/hotspots.geojson`.
4. **Style stations.** *Properties ▸ Symbology ▸ Categorized* on `type`: hospital, fire and police,
   each with a different marker shape as well as a different colour. *Labels*: `name`.
5. **Style roads.** A single thin grey line. After integration, use *Graduated* on a `factor`
   attribute (a sequential single-hue ramp, light to dark).
6. **Coverage (optional).** *Vector ▸ Geoprocessing ▸ Buffer* on a station layer reprojected to
   EPSG:32643 (UTM 43N, metres), distance 1000.
7. **Label honestly.** Add a text box "Stations: illustrative; roads: synthetic grid" until the real
   data replaces them.
8. **Save** as `gis/emergency_sim.qgz` (*Project ▸ Save As*), and export figures with
   *Project ▸ Layouts*.

Commit the `.qgz` only after QGIS has saved it. Don't hand-write or fake one.
