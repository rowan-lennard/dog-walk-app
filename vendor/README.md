# Vendored libraries

Copied from npm so the map doesn't depend on a CDN.

| File | Package | Licence |
|---|---|---|
| maplibre-gl.js, maplibre-gl.css | maplibre-gl 5.24.1 | BSD-3-Clause (see maplibre-gl.LICENSE.txt) |
| pmtiles.js | pmtiles 4.5.0 | BSD-3-Clause |
| basemaps.js | @protomaps/basemaps 5.7.2 | BSD-3-Clause |
| tide-predictor.js | @neaps/tide-predictor 0.11.0 (github.com/openwatersio/neaps) | MIT |

To update, run `npm pack <package>@<version>` and copy the files from `package/dist`.

`data/tides.json` is made by `tools/build_tides.mjs` from @neaps/tide-database (MIT), which carries the TICON-4 tide constants (CC BY 4.0).
