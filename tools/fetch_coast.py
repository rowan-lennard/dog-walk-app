"""Fetch Natural England's King Charles III England Coast Path route and coastal margin (Open Government Licence)
for the Somerset coast and save them as small GeoJSON in data/coast.json. Run by .github/workflows/fetch-coast.yml.
Each feature has k: ecp (route) or margin (coastal access land)."""
import json, sys, urllib.parse, urllib.request
BASE = "https://services.arcgis.com/JJzESW51TqeY9uat/ArcGIS/rest/services/%s/FeatureServer/0/query"
BBOX = "-3.40,51.10,-2.60,51.52"
def fetch(service, tol):
    feats, off = [], 0
    while True:
        q = dict(where="1=1", geometry=BBOX, geometryType="esriGeometryEnvelope", inSR=4326, spatialRel="esriSpatialRelIntersects",
                 outFields="*", outSR=4326, f="geojson", maxAllowableOffset=tol, geometryPrecision=6, resultOffset=off, resultRecordCount=200)
        req = urllib.request.Request(BASE % service + "?" + urllib.parse.urlencode(q), headers={"User-Agent": "dog-walk-app (github.com/rowan-lennard/dog-walk-app)"})
        d = json.load(urllib.request.urlopen(req, timeout=120))
        if "error" in d: sys.exit("%s: %s" % (service, d["error"]))
        feats += d["features"]; off += len(d["features"])
        print(service, "got", len(feats))
        if not d["features"] or not (d.get("exceededTransferLimit") or d.get("properties", {}).get("exceededTransferLimit")): break
    return feats
out = []
for service, k, tol in (("England_Coast_Path_Route", "ecp", 0.00002), ("England_Coast_Path_Coastal_Margin", "margin", 0.00004)):
    for f in fetch(service, tol):
        if f.get("geometry"): out.append({"type": "Feature", "properties": {"k": k}, "geometry": f["geometry"]})
json.dump({"type": "FeatureCollection", "features": out}, open("data/coast.json", "w"), separators=(",", ":"))
import collections; print(collections.Counter(f["properties"]["k"] for f in out))
