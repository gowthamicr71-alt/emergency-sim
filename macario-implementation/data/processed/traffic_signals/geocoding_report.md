# Signal junction geocoding report

Queried names: 235 of 242 unique cleaned names. Source: OpenStreetMap Nominatim (approved by the owner for signal junctions only). Attribution: (c) OpenStreetMap contributors, ODbL 1.0. Usage: one request per second, single thread, cached.

- accepted: 24 (includes one manual accept: Jalahalli Cross, see manual_overrides.json; 23 from automatic matching)
- ambiguous (manual review): 46
- unresolved: 165
- not queried (name too short): 7
- total: 242 (counts re-derived from geocoding_results.json, status field, on the current file)

Nominatim returns suburb and locality centroids for most names. Those are rejected, because a locality centre is not a junction. Unresolved junctions have no coordinates in this project.
