"""Fetch National Trust open data (land open to the public on foot) for the Somerset coast and save it as small GeoJSON
in data/nt.json. Run by .github/workflows/fetch-nt.yml. Each feature has k (open or limited) and n (the NT's name for the place).
The data is captured at about 1:50,000 scale, so the edges are a guide, not exact ownership lines."""
import json, sys, urllib.parse, urllib.request
ROOT = "https://services-eu1.arcgis.com/NPIbx47lsIiu2pqz/arcgis/rest/services/%s/FeatureServer/0/query"
BBOX = "-3.40,51.10,-2.60,51.52"
SERVICES = (("National_Trust_Open_Data_Land_Always_Open", "open"), ("National_Trust_Open_Data_Land_Limited_Access", "limited"))
def fetch(service):
    feats, off = [], 0
    while True:
        q = dict(where="1=1", geometry=BBOX, geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects",
                 outFields="*", outSR=4326, f="geojson", maxAllowableOffset=0.00003, geometryPrecision=6, resultOffset=off, resultRecordCount=200)
        req = urllib.request.Request(ROOT % service + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "dog-walk-app (github.com/rowan-lennard/dog-walk-app)"})
        d = json.load(urllib.request.urlopen(req, timeout=120))
        if "error" in d: raise RuntimeError(d["error"])
        feats += d["features"]; off += len(d["features"])
        print(service, "got", len(feats))
        if not d["features"] or not (d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")): break
    return feats
out, ok = [], 0
for service, k in SERVICES:
    try: feats = fetch(service)
    except Exception as e:
        print("SKIPPED", service, e); continue
    ok += 1
    for f in feats:
        p = f.get("properties") or {}
        name = p.get("Name") or p.get("NAME") or p.get("name") or ""
        if f.get("geometry"): out.append({"type": "Feature", "properties": {"k": k, "n": name}, "geometry": f["geometry"]})
if not ok: sys.exit("no National Trust service answered")
json.dump({"type": "FeatureCollection", "features": out}, open("data/nt.json", "w"), separators=(",", ":"))
import collections; print(collections.Counter(f["properties"]["k"] for f in out)); print(sorted({f["properties"]["n"] for f in out}))
