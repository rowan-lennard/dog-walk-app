"""Names for the open access land on the map. Natural England's access layer has no names, so this asks OpenStreetMap
(Overpass) for named nature reserves, parks, commons, heaths, National Trust land and the like, keeps the ones that lie mostly
on open access land (data/access.json), and writes one label point each to data/access-names.json.
Run by .github/workflows/fetch-access.yml after tools/fetch_access.py. Usage: fetch_access_names.py [overpass.json]
(the optional file is a saved Overpass answer, for testing)."""
import json, sys, urllib.parse, urllib.request
from shapely.geometry import shape, Polygon, LineString, Point, mapping
from shapely.ops import unary_union, polygonize
BBOX = "51.10,-3.40,51.52,-2.60"
Q = """[out:json][timeout:180];
(nwr["designation"="access_land"]["name"](%(b)s);
 nwr["leisure"~"^(nature_reserve|park|common)$"]["name"](%(b)s);
 nwr["boundary"~"^(protected_area|national_park)$"]["name"](%(b)s);
 nwr["landuse"~"^(recreation_ground|village_green)$"]["name"](%(b)s);
 nwr["natural"~"^(heath|grassland|scrub|wood)$"]["name"](%(b)s);
 nwr["owner"~"National Trust"]["name"](%(b)s););
out geom tags;""" % {"b": BBOX}
def get():
    if len(sys.argv) > 1: return json.load(open(sys.argv[1]))
    for url in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter"):
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": Q}).encode(), headers={"User-Agent": "dog-walk-app (github.com/rowan-lennard/dog-walk-app)"})
            return json.load(urllib.request.urlopen(req, timeout=240))
        except Exception as e: print("overpass failed", url, e)
    return {"elements": []}
def poly_of(e):
    ll = lambda g: [(p["lon"], p["lat"]) for p in g]
    if e["type"] == "way" and e.get("geometry") and len(e["geometry"]) > 3 and e["geometry"][0] == e["geometry"][-1]:
        return Polygon(ll(e["geometry"])).buffer(0)
    if e["type"] == "relation":
        outer = [LineString(ll(m["geometry"])) for m in e.get("members", []) if m.get("type") == "way" and m.get("role", "outer") in ("outer", "") and m.get("geometry")]
        inner = [LineString(ll(m["geometry"])) for m in e.get("members", []) if m.get("type") == "way" and m.get("role") == "inner" and m.get("geometry")]
        if not outer: return None
        o = unary_union(list(polygonize(unary_union(outer))))
        if inner: o = o.difference(unary_union(list(polygonize(unary_union(inner)))))
        return o.buffer(0)
    return None
access = unary_union([shape(f["geometry"]).buffer(0) for f in json.load(open("data/access.json"))["features"]])
seen, out = set(), []
for e in get().get("elements", []):
    name = e.get("tags", {}).get("name")
    if not name or name in seen: continue
    try:
        p = poly_of(e)
        if p is None or p.is_empty: continue
        inter = p.intersection(access)
        if inter.is_empty or inter.area < .3 * p.area: continue  # mostly open access land only
        parts = [q for q in getattr(inter, "geoms", [inter]) if q.geom_type == "Polygon"]
        if not parts: continue
        pt = max(parts, key=lambda q: q.area).representative_point()
    except Exception as ex:
        print("skip", name, ex); continue
    seen.add(name)
    out.append({"type": "Feature", "properties": {"n": name}, "geometry": {"type": "Point", "coordinates": [round(pt.x, 5), round(pt.y, 5)]}})
json.dump({"type": "FeatureCollection", "features": out}, open("data/access-names.json", "w"), separators=(",", ":"))
print(len(out), "named areas:", sorted(seen))
