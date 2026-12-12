"""Adds 'ext' to data/zones.json: for each stretch, the ground the tide uncovers below the beach we have
mapped, down to the lowest tide (the 0 m line in data/tide-water.json). Run after build_zones.py:
    python3 tools/build_reach.py data/zones.json data/tide-water.json
The councils' orders name "the beach" on a plan we can't read, so the page draws this extra ground as
'not confirmed' unless data/rules.json says the order reaches the low water mark ("reach": "low").
Each bit of ground goes to the nearest stretch, and stops at the stretch's own north and south ends."""
import json, sys
import numpy as np, shapely
from shapely.geometry import shape, mapping, box, MultiPoint, Point
from shapely.ops import unary_union, transform
from pyproj import Transformer
zp, tp = sys.argv[1], sys.argv[2]
to_m = Transformer.from_crs(4326, 27700, always_xy=True).transform
to_ll = Transformer.from_crs(27700, 4326, always_xy=True).transform
res = json.load(open(zp)); tide = json.load(open(tp))
fix = lambda g: shapely.make_valid(g).buffer(0)
Z = {k: fix(transform(to_m, shape(v['geom']))) for k, v in res['zones'].items()}
lo = fix(transform(to_m, shape(tide['levels'][0]))); hi = fix(transform(to_m, shape(tide['levels'][-1])))
inter = hi.difference(lo).difference(unary_union([g.buffer(0) for g in Z.values()]).buffer(2)).buffer(0)
# nearest stretch: Voronoi cells of points along each stretch's outline
names, pts = [], []
for k, g in Z.items():
    if k == 'marine': continue  # the lake has its own water
    for p in getattr(g, 'geoms', [g]):
        b = p.exterior; n = max(int(b.length // 25), 8)
        for i in range(n): pts.append(b.interpolate(i * b.length / n)); names.append(k)
vor = shapely.voronoi_polygons(MultiPoint(pts), extend_to=box(*inter.bounds).buffer(5000))
cells = {}
for c in vor.geoms:
    j = next((i for i, p in enumerate(pts) if c.contains(p)), None)
    if j is not None: cells.setdefault(names[j], []).append(c)
ext = {}
for k, cs in cells.items():
    minx, miny, maxx, maxy = Z[k].bounds
    area = unary_union(cs).intersection(box(minx - 3000, miny - 60, maxx + 3000, maxy + 60)).intersection(inter)
    keep = [p for p in getattr(area, 'geoms', [area]) if p.geom_type == 'Polygon' and p.area > 3000]
    if not keep: continue
    g = unary_union(keep).simplify(8)
    ext[k] = json.loads(json.dumps(mapping(transform(to_ll, g))), parse_float=lambda s: round(float(s), 5))
    print(k, round(g.area / 1e4, 1), 'ha')
res['ext'] = ext
# Label spots: along each stretch, every ~250 m north to south, the middle of the widest bit of the stretch
# at that latitude. The page repeats the name at these, so one is always near the middle of what is on screen.
from shapely.geometry import LineString
labels = {}
for k, g in Z.items():
    minx, miny, maxx, maxy = g.bounds; pts = []
    y = miny + 100
    while y < maxy - 50 or not pts:
        seg = g.intersection(LineString([(minx - 10, y), (maxx + 10, y)]))
        parts = [q for q in getattr(seg, 'geoms', [seg]) if q.geom_type == 'LineString' and q.length > 8]
        if parts:
            q = max(parts, key=lambda a: a.length); c = q.interpolate(.5, normalized=True)
            if g.contains(c) or g.distance(c) < 1: pts.append(c)
        y += 250
        if y > maxy + 250: break
    if not pts: pts = [g.representative_point()]
    labels[k] = [[round(v, 5) for v in to_ll(p.x, p.y)] for p in pts]
res['labels'] = labels
print({k: len(v) for k, v in labels.items()})
json.dump(res, open(zp, 'w'), separators=(',', ':'))
