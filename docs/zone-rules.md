# Zone design rules

How beach zones look and behave on the map. These are Rowan's decisions, written down so that when we add a new
stretch or region we apply them from the start and don't repeat the same corrections. If a rule changes, change it here too.

## What a zone is
- One zone per stretch of beach, with one rule (off lead, on lead, no dogs, or not confirmed). The rule comes from `data/rules.json`
  and always links to its council source with a "checked" date. Never show an unconfirmed rule as fact.
- A zone is **one merged shape**: the mapped beach plus the ground the tide uncovers below it (see "Where zones go" below).
  Don't draw the upper and lower parts as separate pieces. The high tide line is drawn above the zone, so people can still
  see which part of the beach is always out of the water.

## Where zones go (the ground rules)
1. **The zone answers the legal question, over any ground.** It covers everything the rule covers, sand or mud. The mud
   boundary is churned by the tide every day, so "sand = allowed, mud = not" would falsely imply safety. Mud is a
   safety matter, handled three ways (see rule 5): its own ground colour, a hazard symbol, and a warning line on the beach card.
2. **Zones go down to the lowest tide line**, over whatever ground is there (EMODnet 0 m depth line). Not past it: the zone
   stops at the line the map draws.
3. **Where an order covers only the top of the beach**, we still extend the same rule down to low water over sand, as a
   precaution (you could still get in trouble on the lower sand). This is `ext: "same"` in `rules.json`, with an `extNote`
   saying so. Where an order has no seaward limit and we can't say, leave `ext` out: the lower ground then shows as
   **not confirmed** (violet).
4. **Where no order covers the sand at all** (for example Sand Bay), the stretch's rule extends to low water over sand too.
5. The ground underneath (sand, mud, saltmarsh) comes from real data, not from the zone: Environment Agency LiDAR for the
   sea edge, Natural England for mud and saltmarsh. OpenStreetMap is only a backup. Mud shows as its own ground colour under the
   paws; a stretch with 10% or more Natural England mud gets the card line "Soft mud is possible below the sand, and it shifts
   with the tide. Check before letting your dog run" (`muddy` in `zones.json`, from `build_reach.py`), and the hazard symbol
   (`hazards` in `zones.json` + `rules.json`) marks the worst flats. **The zone has no colour fill of its own**, so the true ground
   shows through. Never put a yellow sand base under a zone.

## Shapes and cuts
- Where one stretch ends and the next begins, the cut runs **square to the shore at that point**, not along a line of
  latitude and not straight across. (`tools/build_reach.py` estimates the shore direction from the high tide line.)
- Breaks follow a landmark where there is one (Grand Pier, Burnham jetty) or run at right angles to the shore.
- Piers and jetties are not part of a zone. Car parks on the sand stay cut out.
- Zones are fixed shapes. They do not grow or shrink with the tide: the tide's water is drawn **over** the zone.

## How a zone looks
- **Outline plus pattern only.** No fill colour.
  - Off lead: teal tilted paw prints. Scattered at random, mixed sizes, any direction, but evenly spaced so coverage looks
    consistent. Small (about a third of their first size). The pattern tile has a fixed seed so it never changes.
  - On lead: amber tilted bones.
  - No dogs: red stripes (one red only, `#d7392b`) with the same red at 18% behind.
  - Not confirmed: violet (`#7a4fd0`) stripes, the same thickness as the red stripes but turned 90 degrees, a light violet
    wash, a thin violet edge. No question marks. Unconfirmed lower ground is fainter.
- **Outline in the rule's own colour, thin**, drawn just inside the shape, around the whole merged zone. Never a dark or thick
  outline. A stretch with no extension outlines its beach.
- **A selected beach gets no highlight** (no glow, shadow or thick border). Tapping it pans and zooms to fit it above the card,
  and its name label turns the rule's colour.
- The map is always the light style. Only menus, cards and tabs follow the phone's dark mode.
- Key swatches use the rule colour plus its pattern, never yellow.

## Labels
- **One label per stretch**, never repeated down its length. Put it in the middle of the stretch and about a third of the way
  out from the shore, because people look and pan near the shore, even where the zone runs a long way into the sea.
- Names are title case. Stretch names come from `rules.json` and are tidied in the page.
- Labels sit on top of everything except icons (car parks, bus stops, hazards, the location dot).
- Each green space and each reserve is named once (no repeats).

## Headline and card
- The headline answers for one spot only: a tapped beach, a dropped pin, or your location on or near a beach. Otherwise it shows
  a slim hint, never a rule for "whatever is in the middle of the screen".
- A selected beach is named in the headline ("Selected: Sand Bay"). A pin off a beach shows "Nearest beach: X, N m".
- The bottom sheet starts fully retracted (handle plus one line). Short answer outside, detail in dropdowns.

## Adding a new stretch or region (checklist)
1. Add the stretch to `data/rules.json` with its rule, times, source link and checked date. Mark `confirmed` honestly.
2. Run the pipeline: `tools/build_zones.py`, then `tools/build_reach.py` (extension, cuts, labels). Both need the data from
   the Actions (OSM, LiDAR/bathymetry, habitats).
3. Check the ground rules above on screen at low tide: zone over all ground down to the lowest tide line, cuts square to
   the shore, one label, outline and pattern only.
4. Re-check at the end: tide fill over the zone, the high tide line above it, the key still matching.
5. Record anything new here.

## Open points
- Both Weston orders ended 12 Oct 2026 and the plans we trace are from 2023 and 2014: re-check against renewed orders.
- Natural England calls most of the bay mudflat, so nearly every stretch carries the mud line. Hazard symbols exist only at Weston, Berrow and Burnham; add more if the councils name other flats.

- Zones never run over roads (6 m either side of primary/secondary/tertiary/residential/unclassified is cut out, far-side lawn strips dropped), and the seam at the Grand Pier keeps the pier's own line out to low water (build_reach.py).
- Zones end where the real beach ends: Sand Bay is cut at the Sand Point headland in the north (along the spur) and just south of the Beach Road car park in the south (square to the shore), where it turns rocky. Check each new stretch for headlands and rocky ends.
- No slivers: parts thinner than 6 m and holes under 400 m2 are dropped (build_reach.py). Outline and pattern come from the same shape (`whole`, not simplified), so paws never sit outside the line.
- **Zones never overlap.** Each stretch's own ground is clipped to its band, then the lower ground is cut so it never covers
  another stretch's ground. Shared edges are drawn once, centred on the line, in the stricter colour (no dogs over on lead over
  off lead), so two zones meeting never make a thick double line.
- **Not beach, not zone:** roads (6 m either side of the centre line), parks, paved/pedestrian areas and (for Weston main) anything the base map does not draw as beach are cut out of zones. The base-map tiles are the source, so the zone always lines up with what is drawn.
- **River channels that stay wet at low tide are never part of a zone** (the Parrett, the Axe mouth). They are found from the tide data (narrow arms of the water still there 1 m above chart datum, south of Uphill only, because further north the same test would catch the bays).
- **Zones run up to the headland** at either end of a beach (Sand Bay: Sand Point; Brean: Brean Down). Check each new stretch's ends.
- **Paths that cross a no-dogs area** (the Knightstone causeway to the Marine Lake island) are drawn as a promenade-style line with their own rule, marked not confirmed unless the council says on lead or off lead.
- **Ground in front of a headland or lake follows the nearest beach rule.** The sand and low ground in front of Marine Lake and Birnbeck follow Weston north beach (only the lake itself is the lake's rule), so there are no unexplained gaps between stretches. The seam at a pier is one straight line from the pier out to low water.
- **The Axe mouth is a river, not a beach.** Weston south beach stops at the yacht club; the river mouth and its flats are left out of any zone.
- Open: the Parrett mouth at Burnham is wider than the channel test catches, so the violet "not confirmed" ground there still crosses the river.

## Hand edits and the error finder (temporary tools)
- Hand edits live in data/zone-edits.json, apart from the generated zones. After any rebuild run build_zones.py, build_reach.py, tools/apply_zone_edits.py, then tools/find_zone_errors.py, so edits are reapplied and the problem list is refreshed.
- Tap fill (editor button) uses data/zone-pieces.json from tools/build_zone_pieces.py: the ground near the zones cut along roads, piers, buildings, the base map's beach/park/paved edges, the lowest and highest tide lines and the high-water line. Tapping a piece adds it to the picked stretch (taking it from any other), or removes it if it is already there. Run it after apply_zone_edits.py.
- The error finder (editor, Check button) lists gaps inside a zone, unassigned beach between zones, thin slivers, and zones over roads, piers or buildings. Each can be filled, removed or left.

## Status of hand-edited ground
- Edits are kept apart from the generated shapes (data/zones-generated.json + data/zone-edits.json -> data/zones.json via tools/apply_zone_edits.py).
- On stretches whose order doesn't clearly reach the low-water ground (Burnham), that ground stays "not confirmed" (violet) after edits. Ground you add takes the status of the ground it joins: confirmed only if it touches nothing but confirmed ground, otherwise not confirmed.

## Edges follow the map's own shapes
- Where a zone edge follows something the map draws, it uses the map's own shape for it, not an estimate. The shapes are read from the same base-map tiles the map draws (data/somerset.pmtiles): roads, piers, buildings, parks and paved areas, the beach edge. The high-water line is the line the map draws.
- Roads are cut out at the width the map draws them at zoom 17 (the zoom used when fixing an edge), including their thin outline: about 3.7 m for a main road and 2.7 m for a minor one. The old 6 m margin on each side is gone. MapLibre draws lines in screen pixels, so a road is wider on the page at low zoom; zoom 17 is the one reference.
- Roads, piers, buildings and the park/paved areas are cut out exactly. A zone edge within 10 m of one of them is extended right up to it, so there is no strip and no overlap. The strip the old road cut took away is given back to the zone beside it.
- A zone edge within 10 m of the beach edge or the high-water line is moved onto that line.
- Not moved: edges shared with another stretch (the straight cuts between stretches), and limits traced from council plans. They are not drawn on the map, so there is nothing to match, and moving them would change the rule.
- The sea edge (lowest tide) is a model and does not follow a drawn line.
- Order after a rebuild: build_zones.py, build_reach.py (result saved as data/zones-generated.json), tools/apply_zone_edits.py (adds hand edits from data/zone-edits.json, writes data/zones.json), tools/snap_zones.py, tools/find_zone_errors.py, tools/build_zone_pieces.py. Hand edits are never kept inside the generated file.
