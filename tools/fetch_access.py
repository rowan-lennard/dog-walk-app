"""Fetch Natural England's CRoW Act 2000 Access Layer (open access land, Open Government Licence) for the Somerset coast
and save it as small GeoJSON in data/access.json. Run by .github/workflows/fetch-access.yml. Every feature has k: access."""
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
for service, k, tol in (("CRoW_Act_2000_Access_Layer", "access", 0.00004),):
    for f in fetch(service, tol):
        if f.get("geometry"): out.append({"type": "Feature", "properties": {"k": k}, "geometry": f["geometry"]})
json.dump({"type": "FeatureCollection", "features": out}, open("data/access.json", "w"), separators=(",", ":"))
import collections; print(collections.Counter(f["properties"]["k"] for f in out))
