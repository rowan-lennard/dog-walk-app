# Dog beach map: handover

Handover notes for continuing this project in a new Claude project. Written 10 Dec 2026.

## What it is
(Zone look and behaviour rules: docs/zone-rules.md.)


A map-first web app for dog owners and walkers. You pick a day and time, and it shows which stretches of beach are **off lead OK**, **on lead**, or **no dogs**, using real council rules that change by season and time of day. Every stretch links to its source.

The prototype covers the Somerset coast from Sand Bay to Burnham-on-Sea.

- Live: https://rowan-lennard.github.io/dog-walk-app/
- Repo: github.com/rowan-lennard/dog-walk-app (public, GitHub Pages from `main`, root)

## Decisions so far (Rowan's)

- **A real geographic map, not a diagram.** A strip-map version was tried and rejected.
- **Real map underneath:** a self-hosted Protomaps file of OpenStreetMap data, drawn by MapLibre with our own style (decided 10 Dec 2026), hosted on GitHub Pages. Claude artifact pages can't load map files, so the app lives outside Claude.
- **Keep people near the coast:** soft pan limits a few km beyond the covered stretches, a minimum zoom, and a faded mask over everything more than about 1.5 km from a stretch. Navigate by beach: search, Near me, and previous/next stretch along the coast (buttons or swipe on the stretch card).
- **Stretches are polygons from OpenStreetMap beach shapes, not lines.** Lines looked janky when zooming and didn't align.
- **No landmark labels.** The base map already shows them.
- **Keep:** the colour scheme (teal off lead, amber on lead, hatched red no dogs) and a source link for every stretch.
- **Drop:** OpenStreetMap tag readouts.
- **Komoot-style bottom sheet** that rests low (headline only) and drags to half or full. Content is in fold-out sections: Stretches, Coming up, Key and sources. On wide screens it becomes a left side panel.
- **The Stretches list only shows stretches visible in the current map view.**
- **Expansion:** region by region, not the whole UK at once. South West first.

## How it works

`index.html` is a single page. It loads MapLibre GL JS, pmtiles and @protomaps/basemaps from `vendor/` (no CDN), contains the logic, and fetches `data/rules.json` for the rules and `data/zones.json` for the shapes and the inland mask.

The base map is `data/somerset.pmtiles`, built by `.github/workflows/build-basemap.yml` from the daily Protomaps build. Its area and zoom are in `tools/basemap.env`; editing that file, or running the workflow by hand, rebuilds it. The workflow also copies the Noto Sans fonts (Latin ranges only) into `fonts/` and the map icons into `sprites/`. The style is "Seaside" (option D, agreed 10 Dec 2026; spec in the project files at `map-style/seaside-style-spec.md`): `basemaps.layers()` with the spec's light and dark colours, plus our own layers for the coastal band, dotted mud flats, coastline hairline, rule areas (inset outlines in the rule colour, single-red stripes for no dogs) and piers drawn above the rule areas. Shop and café icons are off. Map labels use Noto Sans: Rowan tried Fraunces labels and preferred the plain font for reading at a glance (10 Dec 2026). Fraunces is only in the page headings. The sheet leads with a plain answer for the stretches in view instead of km.

Since added: real depth lines from EMODnet's seabed grid (`data/bathy.tif`, fetched by the "Fetch seabed depths" workflow; heights are metres above Lowest Astronomical Tide), drawn as the lowest-tide line (solid), 2 m (dashed) and 5 m (dotted), with a tap card that explains the tide; a labelled high-tide line from the OSM coastline (mean high water springs) drawn over the beach areas near our stretches; italic water names (OSM bays plus the Bristol Channel); they are a rough guide (about 115 m detail), not for navigation; promenades (Weston solid amber; Burnham Esplanade a thin violet line as unconfirmed); car parks, bus stops and access points from our OSM fetch; a folding attribution; and hazard markers. Hazard wording and sources are in `data/rules.json` (checked 10 Dec 2026), and their positions come from the OSM mud flats in `build_zones.py`.

### Rules model

The rules live in `data/rules.json` (since 10 Dec 2026), separate from the page code. Each stretch has a default status and optional exceptions, plus its sources, a checked date and whether it is confirmed:

```json
"main": { "name": "Weston main beach", "span": "Grand Pier to Royal Sands", "default": "off",
  "times": [{ "dogs": "no", "from": "05-01", "to": "09-30", "hours": [9, 19] }],
  "promenade": "weston", "notes": ["..."], "sources": ["ns-beaches"], "checked": "2026-12-06", "confirmed": true }
```

- `default` and `dogs` are `off`, `lead` or `no`.
- `times` are checked in order, and the first match wins. `from` and `to` are MM-DD, inclusive. `hours` is an optional [start hour, end hour) range.
- `sources` are keys into the file's `sources` list, so a council link is written once. Promenades and hazards work the same way. A promenade with `confirmed: false` is drawn as a thin violet line and labelled "Not confirmed".
- A stretch with `confirmed: false` needs a `text` starting "Not confirmed". The map draws it with violet stripes (the no-dogs stripes turned 90 degrees, picked by Rowan on 10 Dec 2026) and a thin violet edge, gives it a violet "Not confirmed" badge, leaves out the month strip, and never shows its `default` or `times`. Keep its `notes` free of rules stated as fact.
- `tools/check_rules.py` (run by the "Check beach rules" workflow) fails if anything lacks a source or checked date, or if an unconfirmed entry's text doesn't start "Not confirmed".
- The same model is used for the headline, the "Coming up" list and the month-by-month strip. "Coming up" steps hour by hour for up to a year and reports changes.

### Data pipeline

1. `tools/query.overpassql` is the Overpass query. It fetches beaches, sand, tidal flats, piers, coastline and named landmarks in the bbox 51.20,-3.12 to 51.40,-2.90.
2. A GitHub Action (`.github/workflows/fetch-osm.yml`) runs it and commits `data/osm.json`. It runs when the query or workflow file changes, or manually. This is needed because Claude's sandbox can't reach Overpass, but GitHub can.
3. `tools/build_zones.py data/osm.json data/zones.json` (Python with shapely and pyproj) cuts the beach polygons into stretches at the council's landmarks, each cut at right angles to the shore (the Burnham jetty cut follows the jetty as mapped) and writes simplified GeoJSON plus approximate km.
   - Weston uses OSM way 355421401, cut at the Grand Pier (51.3478) and Royal Sands (51.3345).
   - Brean and Berrow use OSM way 1375708798, "Berrow Sands".
   - Burnham's three areas: OSM only maps a thin upper-beach strip there, so the script adds a 110 m strip seaward of the coastline. It closes gaps with a 45 m buffer in and out, then trims to each band. Bands: Maddocks Slade 51.2419, the Pavilion 51.2371, the Jetty 51.2347, the sailing club 51.2270.
   - Sand Bay is OSM relation 544562. Marine Lake is OSM relation 9197522 plus beach way 661613455.

## Stretches and sources (checked 6 Dec 2026)

| Stretch | Rule | Source |
|---|---|---|
| Sand Bay | Off lead any time | North Somerset Council, animals on the beach |
| Weston Marine Lake (north of Knightstone) | No dogs all year, including the water and lower apron; the causeway crossing is allowed | North Somerset Council, dog control PSPO |
| Weston north beach (Knightstone to Grand Pier) | Off lead any time | NSC |
| Weston main beach (Grand Pier to Royal Sands) | No dogs 1 May to 30 Sep, 9am to 7pm, including the water; off lead otherwise | NSC |
| Weston south beach (Royal Sands to Uphill) | Off lead any time | NSC |
| Weston promenade | On lead at all times (text only, not drawn) | NSC |
| Brean and Berrow (Brean Down to Maddocks Slade) | Allowed all year, under control or on a lead; cars drive and park on the beach | Somerset Council |
| Burnham area 3 (Maddocks Slade to Pavilion) | No dogs 1 May to 30 Sep, including the esplanade steps | Somerset Council |
| Burnham area 1 (Pavilion to Jetty) | No dogs all year, on the sand, the jetty and the esplanade steps | Somerset Council |
| Burnham area 2 (Jetty to Yacht Club) | No dogs 1 May to 30 Sep, including the esplanade steps | Somerset Council |
| Burnham Esplanade | **Lead rule unconfirmed.** The PSPO covers it, but no lead wording was found | Somerset Council |

Source URLs:

- https://n-somerset.gov.uk/my-services/libraries-leisure-open-spaces/beaches-coast/animals-beach
- https://www.n-somerset.gov.uk/my-services/community-safety-crime/public-space-protection-orders/dog-control
- https://somerset.gov.uk/beaches-ports-and-flooding/dogs-and-other-animals-on-beaches

## Known issues and caveats

- Stretch boundaries are approximate latitude cuts at landmarks, not the councils' exact mapped lines.
- The km figures are rough: they use the north–south extent, and Sand Bay uses half its hull perimeter.
- The headline km covers all stretches, not just the ones in view.
- The promenade lead rules are shown as text only, not drawn on the map.
- The base map follows the phone's dark mode when the page loads, but doesn't switch live.
- PSPOs last up to 3 years, so the rules need re-checking. Show "last checked" dates.

## Feature backlog (ideas discussed)

- **Route checker:** upload a GPX and see the on-lead and off-lead split. Rowan has a Burnham loop GPX.
- **Alerts** for saved beaches before a seasonal ban starts. "Coming up" already computes these.
- **Car-free access:** beaches and walks reachable by bus or train with a dog.
- **Reactive-dog mode:** quiet times, wide paths, secure fields to hire.
- **Hazard layer:** livestock, cliffs, tidal cut-off and mud, cars on the sand, washed-up palm oil.
- **Professional walker layer:** limits on the number of dogs per person, which vary by council.
- **Buggy and dog routes:** step-free routes with off-lead stretches.
- **"Report a change" button** for crowd-sourced corrections.
- **Monetisation:** ads, dog-friendly café and stay listings, a small paid tier for alerts.

## Next steps

1. Add the next stretch of coast, for example Clevedon and Portishead, or the Devon and Dorset hotspots. Collect the council rules, extend the Overpass bbox, and add the bands to `build_zones.py`.
2. Make the headline km follow the map view.
3. Draw the promenades from OSM footway or road geometry.
4. Refresh the base map now and then by running the "Build base map" workflow. If the file grows past GitHub's limits, move it to Cloudflare R2.

4b. `tools/build_reach.py data/zones.json data/tide-water.json` (run after build_zones.py) adds `ext` (the ground the tide uncovers below each stretch, down to the 0 m line) and `labels` (label spots along each stretch) to data/zones.json. The page draws `ext` as not confirmed unless the stretch has `"reach": "low"` in data/rules.json (the council order is confirmed to reach the low water mark). `tools/fetch_access_names.py` names open access land from OpenStreetMap (run in the Fetch open access land Action). The map is always the light style; only the menus follow dark mode.
