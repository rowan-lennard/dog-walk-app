"""Fetch Natural England's Priority Habitats Inventory (England) for the Somerset coast: the coastal habitats only
(mudflats, saltmarsh, sand dunes, vegetated shingle and so on), saved as small GeoJSON in data/habitats.json.
Open Government Licence. Run by .github/workflows/fetch-habitats.yml. Each feature has k (mud, marsh, dune, shingle, other) and h (its habitat names)."""
import collections, json, sys, urllib.parse, urllib.request
URL = "https://services.arcgis.com/JJzESW51TqeY9uat/ArcGIS/rest/services/Priority_Habitats_Inventory_England/FeatureServer/0/query"
BBOX = "-3.40,51.10,-2.60,51.52"
WHERE = " OR ".join("MainHabs LIKE '%%%s%%'" % h for h in ("Mudflats", "Coastal saltmarsh", "Coastal sand dunes", "Coastal vegetated shingle", "Saline lagoons", "Sheltered muddy gravels", "Maritime cliff", "Coastal"))
def kind(h):
    h = h.lower()
    if "mudflat" in h: return "mud"
    if "saltmarsh" in h: return "marsh"
    if "sand dune" in h: return "dune"
    if "shingle" in h: return "shingle"
    return "other"
feats, off = [], 0
while True:
    q = dict(where=WHERE, geometry=BBOX, geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects",
             outFields="MainHabs", outSR=4326, f="geojson", maxAllowableOffset=0.00005, geometryPrecision=6, resultOffset=off, resultRecordCount=200)
    req = urllib.request.Request(URL + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "dog-walk-app (github.com/rowan-lennard/dog-walk-app)"})
    d = json.load(urllib.request.urlopen(req, timeout=180))
    if "error" in d: sys.exit(str(d["error"]))
    feats += d["features"]; off += len(d["features"]); print("got", len(feats))
    if not d["features"] or not (d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")): break
out, names = [], collections.Counter()
for f in feats:
    if not f.get("geometry"): continue
    h = (f.get("properties") or {}).get("MainHabs") or ""
    names[h] += 1
    out.append({"type": "Feature", "properties": {"k": kind(h), "h": h}, "geometry": f["geometry"]})
json.dump({"type": "FeatureCollection", "features": out, "counts": names.most_common()}, open("data/habitats.json", "w"), separators=(",", ":"))
print(collections.Counter(f["properties"]["k"] for f in out)); [print(n, h) for h, n in names.most_common(25)]
