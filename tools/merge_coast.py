"""Join the England Coast Path pieces in data/coast.json into long unbroken lines with no doubled-up stretches,
so a see-through highlight looks even instead of patchy where pieces overlap. Needs shapely."""
import json
from shapely.geometry import shape, mapping
from shapely.ops import unary_union, linemerge
d = json.load(open("data/coast.json"))
routes = [shape(f["geometry"]) for f in d["features"] if f["properties"]["k"] == "ecp"]
others = [f for f in d["features"] if f["properties"]["k"] != "ecp"]
merged = linemerge(unary_union(routes))
lines = list(merged.geoms) if hasattr(merged, "geoms") else [merged]
feats = [{"type": "Feature", "properties": {"k": "ecp"}, "geometry": mapping(l)} for l in lines if not l.is_empty]
json.dump({"type": "FeatureCollection", "features": feats + others}, open("data/coast.json", "w"), separators=(",", ":"))
print(len(routes), "pieces ->", len(feats), "lines")
