"""Adds 'ext' to data/zones.json: for each stretch, the ground the tide uncovers below the beach we have
mapped, down to the lowest tide (the 0 m line in data/tide-water.json). Run after build_zones.py:
    python3 tools/build_reach.py data/zones.json data/tide-water.json
The councils' orders name "the beach" on a plan we can't read, so the page draws this extra ground as
'not confirmed' unless data/rules.json says the order reaches the low water mark ("reach": "low").
Each bit of ground goes to the nearest stretch, and stops at the stretch's own north and south ends."""
import json, sys
import numpy as np, shapely
from shapely.geometry import shape, mapping, box, MultiPoint, Point, Polygon, LineString
from shapely.ops import unary_union, transform
from pyproj import Transformer
zp, tp = sys.argv[1], sys.argv[2]
to_m = Transformer.from_crs(4326, 27700, always_xy=True).transform
to_ll = Transformer.from_crs(27700, 4326, always_xy=True).transform
res = json.load(open(zp)); tide = json.load(open(tp))
fix = lambda g: shapely.make_valid(g).buffer(0)
Z = {k: fix(transform(to_m, shape(v['geom']))) for k, v in res['zones'].items()}
lo = fix(transform(to_m, shape(tide['levels'][0]))); hi = fix(transform(to_m, shape(tide['levels'][-1])))
# Weston main beach: the area of the council's plan for order WSM-01 (summer dog ban) is bigger than the mapped sand.
# Traced by hand from the plan (about +/-30 m): its east edge is the promenade, which is where our stretch's east edge
# runs, and its west edge is this far out from there, at fractions of the way from the Grand Pier (0) to Royal Sands (1).
PLAN_MAIN = [(0, 171), (.04, 170), (.11, 188), (.2, 235), (.25, 278), (.32, 297), (.42, 326), (.5, 334), (.62, 305), (.76, 268), (.9, 239), (1, 242)]
def plan_polygon(g):
    minx, miny, maxx, maxy = g.bounds; pts_e, pts_w, xs = [], [], []
    n = int((maxy - miny) // 25) + 1
    for i in range(n + 1):
        y = maxy - (maxy - miny) * i / n; f = i / n
        seg = g.intersection(LineString([(minx - 50, y), (maxx + 50, y)]))
        if seg.is_empty: continue
        xe = seg.bounds[2]; xs.append(xe); d = float(np.interp(f, [a for a, b in PLAN_MAIN], [b for a, b in PLAN_MAIN]))
        pts_e.append((xe, y)); pts_w.append((xe - d, y))
    # the stretch's east edge is notched where car parks are cut out; smooth it (rolling maximum) so the plan area is not
    xm = [max(xs[max(0, j - 4):j + 5]) for j in range(len(xs))]
    ds = [e[0] - w[0] for e, w in zip(pts_e, pts_w)]
    pts_e = [(xm[j], pts_e[j][1]) for j in range(len(xs))]; pts_w = [(xm[j] - ds[j], pts_w[j][1]) for j in range(len(xs))]
    return Polygon(pts_e + pts_w[::-1]).buffer(0).buffer(8).buffer(-8)
from shapely.geometry import Polygon, LineString
if 'main' in Z:
    pm = plan_polygon(Z['main'])
    # car parks on the sand stay cut out, as in build_zones.py
    osm = json.load(open('data/osm.json')); parks = []
    for e in osm['elements']:
        t = e.get('tags', {})
        if e['type'] == 'way' and t.get('amenity') == 'parking' and e.get('geometry') and len(e['geometry']) > 3:
            parks.append(Polygon([to_m(q['lon'], q['lat']) for q in e['geometry']]).buffer(0))
    Z['main'] = unary_union([Z['main'], pm]).buffer(0).difference(unary_union(parks))
    res['zones']['main']['geom'] = json.loads(json.dumps(mapping(transform(to_ll, Z['main'].simplify(3)))), parse_float=lambda s: round(float(s), 5))
    # share of the stretch under water at each tide height, for the new shape
    for i, lv in enumerate(tide['levels']):
        w = fix(transform(to_m, shape(lv)))
        tide['cover']['main'][i] = round(Z['main'].intersection(w).area / Z['main'].area, 2)
    json.dump(tide, open(tp, 'w'), separators=(',', ':'))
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
