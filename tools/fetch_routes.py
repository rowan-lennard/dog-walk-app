"""Major named walking routes (not the coast path, which has its own data): OpenStreetMap walking route relations with a name
that are part of a national, regional or long-distance network (West Mendip Way, Monarch's Way and the like) in our area.
Saves lines to data/routes.json, each with n (name). Run by .github/workflows/fetch-routes.yml (Overpass is blocked from the
cloud sandbox, so it runs in a GitHub Action). Usage: fetch_routes.py [overpass.json]"""
import json, sys, urllib.parse, urllib.request
BBOX = "51.10,-3.40,51.52,-2.60"
Q = """[out:json][timeout:120];
rel["type"="route"]["route"~"^(hiking|foot|walking)$"](%s);
out geom tags;""" % BBOX
def get():
    if len(sys.argv) > 1: return json.load(open(sys.argv[1]))
    import time
    for url in ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter") * 2:
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": Q}).encode(), headers={"User-Agent": "dog-walk-app (github.com/rowan-lennard/dog-walk-app)"})
            d = json.load(urllib.request.urlopen(req, timeout=240))
            if d.get('remark') and not d.get('elements'): raise RuntimeError(d['remark'])
            return d
        except Exception as e: print("overpass failed", url, e); time.sleep(20)
    sys.exit("no answer from Overpass")
import collections
els = get().get("elements", []); print(len(els), "walking route relations; networks:", dict(collections.Counter(e.get("tags", {}).get("network") for e in els)))
for e in els[:6]: print(' sample', e.get('tags',{}).get('name'), e.get('tags',{}).get('network'), len(e.get('members',[])), [list(m.keys()) for m in e.get('members',[])[:1]])
feats = []
for e in els:
    t = e.get("tags", {}); name = t.get("name", "")
    if not name or "coast path" in name.lower() or t.get("network") not in ("iwn", "nwn", "rwn", "lwn"): continue
    lines = [[[round(p["lon"], 5), round(p["lat"], 5)] for p in m["geometry"]] for m in e.get("members", []) if m.get("type") == "way" and m.get("geometry") and len(m["geometry"]) > 1]
    if lines: feats.append({"type": "Feature", "properties": {"n": name, "net": t.get("network")}, "geometry": {"type": "MultiLineString", "coordinates": lines}})
json.dump({"type": "FeatureCollection", "features": feats}, open("data/routes.json", "w"), separators=(",", ":"))
print(len(feats), "routes:", ", ".join(sorted(f["properties"]["n"] for f in feats)))
