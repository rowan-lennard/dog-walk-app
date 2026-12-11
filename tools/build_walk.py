"""Turn the Overpass answer (data/walk-raw.json) into a small GeoJSON file (data/walk.json) for the map.
Each feature has one property, k: coast, prow, stile, dune or reserve (prow also gets d: footpath/bridleway/byway).
Coordinates are rounded to 6 decimals (about 10 cm). Multipolygon relations are drawn from their closed outer rings only."""
import json, sys
raw = json.load(open(sys.argv[1]))
els = raw["elements"]
coast_ways = {m["ref"] for e in els if e["type"] == "relation" and "Coast Path" in (e.get("tags", {}).get("name", "")) and e.get("tags", {}).get("route") in ("hiking", "foot") for m in e.get("members", []) if m["type"] == "way"}
def pts(g): return [[round(p["lon"], 6), round(p["lat"], 6)] for p in g]
feats, seen = [], set()
def add(k, geom, **extra):
    feats.append({"type": "Feature", "properties": {"k": k, **extra}, "geometry": geom})
def ring_or_line(k, g, **extra):
    c = pts(g)
    if len(c) < 2: return
    closed = c[0] == c[-1] and len(c) >= 4
    if k in ("dune", "reserve") and closed:
        add(k, {"type": "Polygon", "coordinates": [c]}, **extra)
    elif k not in ("dune", "reserve"):
        add(k, {"type": "LineString", "coordinates": c}, **extra)
for e in els:
    t, tags = e["type"], e.get("tags", {})
    if t == "node" and tags.get("barrier") == "stile":
        add("stile", {"type": "Point", "coordinates": [round(e["lon"], 6), round(e["lat"], 6)]})
    elif t == "way" and "geometry" in e:
        if e["id"] in coast_ways: ring_or_line("coast", e["geometry"])
        elif tags.get("natural") == "dune": ring_or_line("dune", e["geometry"])
        elif tags.get("leisure") == "nature_reserve": ring_or_line("reserve", e["geometry"], n=tags.get("name", ""))
        elif tags.get("designation"):
            d = tags["designation"]
            ring_or_line("prow", e["geometry"], d="bridleway" if "bridleway" in d else "byway" if "byway" in d else "footpath")
    elif t == "relation" and "members" in e and "bounds" in e or (t == "relation" and tags.get("natural") == "dune") or (t == "relation" and tags.get("leisure") == "nature_reserve"):
        k = "dune" if tags.get("natural") == "dune" else "reserve" if tags.get("leisure") == "nature_reserve" else None
        if k:
            for m in e.get("members", []):
                if m.get("role") == "outer" and m.get("geometry"): ring_or_line(k, m["geometry"], n=tags.get("name", ""))
json.dump({"type": "FeatureCollection", "features": feats}, open(sys.argv[2], "w"), separators=(",", ":"))
from collections import Counter
print(Counter(f["properties"]["k"] for f in feats))
