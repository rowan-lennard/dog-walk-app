"""Adds 'ext' to data/zones.json: for each stretch, the ground the tide uncovers below the beach we have
mapped, down to the lowest tide (the 0 m line in data/tide-water.json). Run after build_zones.py:
    python3 tools/build_reach.py data/zones.json data/tide-water.json
The councils' orders name "the beach" on a plan we can't read, so the page draws this extra ground as
'not confirmed' unless data/rules.json says the order reaches the low water mark ("reach": "low").
Each bit of ground goes to the stretch whose band of latitude it lies in."""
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
# Zones never run over a road: take the carriageway (centre line, 6 m each side) out of every stretch. Service ways are left
# alone (Burnham's jetty is one, and it is the break between two stretches).
_roads = []
for _e in json.load(open('data/osm.json'))['elements']:
    _t = _e.get('tags', {})
    if _e['type'] == 'way' and _t.get('highway') in ('primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'trunk', 'living_street') and _e.get('geometry') and len(_e['geometry']) > 1:
        _roads.append(LineString([to_m(q['lon'], q['lat']) for q in _e['geometry']]))
ROADS = unary_union(_roads).buffer(6)
for _k in list(Z):
    _g = Z[_k].difference(ROADS)
    if _g.area < Z[_k].area:
        _parts = [p for p in getattr(_g, 'geoms', [_g]) if p.geom_type == 'Polygon' and p.area > 300]
        # strips of lawn left on the far side of a road are not beach: keep only the main pieces
        _parts = [p for p in _parts if p.area > .3 * max(q.area for q in _parts)]
        Z[_k] = unary_union(_parts).buffer(0)
    # slivers: drop parts thinner than 6 m, and little holes (under 400 m2) that cut-outs leave behind
    _o = Z[_k].buffer(-3).buffer(3)
    if not _o.is_empty and _o.area > .9 * Z[_k].area: Z[_k] = _o
    _polys = [p for p in getattr(Z[_k], 'geoms', [Z[_k]]) if p.geom_type == 'Polygon']
    Z[_k] = unary_union([Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area > 400]) for p in _polys])
    if True:
        res['zones'][_k]['geom'] = json.loads(json.dumps(mapping(transform(to_ll, Z[_k].simplify(1.5)))), parse_float=lambda s: round(float(s), 5))
        pass
inter = hi.difference(lo).difference(unary_union([g.buffer(0) for g in Z.values()]).buffer(2)).buffer(0)
# Natural England's mud, only used to flag muddy stretches (zones cover all ground down to low water, mud or sand: the zone
# is the legal answer; mud is a safety warning drawn as ground colour, a hazard symbol and a card line).
_mud = [fix(transform(to_m, shape(f['geometry']))) for f in json.load(open('data/habitats.json'))['features'] if f['properties'].get('k') == 'mud' and f.get('geometry')]
MUD = unary_union(_mud).buffer(0)
# Split the ground the tide uncovers between the stretches with cuts square to the shore. Going north to south, where one
# stretch meets the next, take the point where they meet and the direction the shore runs there (from the outlines of the two
# stretches near that point); the cut is the line through that point at right angles to it. The first and last stretch are cut
# 400 m beyond their own ends. A stretch owns the ground between its two cuts.
from shapely.ops import nearest_points
order = sorted(Z, key=lambda k: -(Z[k].bounds[1] + Z[k].bounds[3]))
def coords_of(g):
    return [c for p in getattr(g, 'geoms', [g]) for c in (p.exterior.coords if p.geom_type == 'Polygon' else [])]
HW = []   # points along the high tide line close to the stretches, to read the direction the shore runs
_zone_area = unary_union(list(Z.values())).buffer(250)
for _g in getattr(hi.boundary, 'geoms', [hi.boundary]):
    for _i in range(int(_g.length // 20) + 1):
        _p = _g.interpolate(_i * 20)
        if _zone_area.contains(_p): HW.append((_p.x, _p.y))
HW = np.array(HW)
def shore_dir(geoms, m, r=450):
    near = HW[np.hypot(HW[:, 0] - m[0], HW[:, 1] - m[1]) < r]
    if len(near) < 6: near = HW[np.hypot(HW[:, 0] - m[0], HW[:, 1] - m[1]) < 3 * r]
    u, sv, vt = np.linalg.svd(near - near.mean(0), full_matrices=False)
    t = vt[0]
    return t if t[1] <= 0 else -t   # pointing south
def side(m, t, sign):
    """half plane on the south (sign +1) or north (-1) side of the cut through m, square to t"""
    n = np.array([-t[1], t[0]]); R = 1e5; t = t * sign
    return Polygon([tuple(m - n * R), tuple(m + n * R), tuple(m + n * R + t * R), tuple(m - n * R + t * R)])
cuts = []   # (point, direction) between order[i] and order[i+1]
for i in range(len(order) - 1):
    A, B = Z[order[i]], Z[order[i + 1]]
    pa, pb = nearest_points(A, B); m = np.array([(pa.x + pb.x) / 2, (pa.y + pb.y) / 2])
    cuts.append((m, shore_dir([A, B], m)))
# Where two stretches meet at a pier, the cut keeps the pier's own line, carried straight out to low water.
_osm = json.load(open('data/osm.json')); _el = {(e['type'], e['id']): e for e in _osm['elements']}
def pier_axis(wid):
    e = _el.get(('way', wid))
    if not e or not e.get('geometry'): return None
    gp = Polygon([to_m(q['lon'], q['lat']) for q in e['geometry']]).buffer(0)
    r = list(gp.minimum_rotated_rectangle.exterior.coords); e1, e2 = (r[0], r[1]), (r[1], r[2])
    ax = max((e1, e2), key=lambda q: (q[1][0] - q[0][0]) ** 2 + (q[1][1] - q[0][1]) ** 2)
    u = np.array([ax[1][0] - ax[0][0], ax[1][1] - ax[0][1]]); u /= np.hypot(*u)
    c = gp.minimum_rotated_rectangle.centroid; t = np.array([-u[1], u[0]])
    return np.array([c.x, c.y]), (t if t[1] <= 0 else -t)
_gp = pier_axis(30751432)
if _gp is not None:
    for i, (m, t) in enumerate(cuts):
        if np.hypot(*(m - _gp[0])) < 300: cuts[i] = _gp; print('cut', i, 'follows the Grand Pier')
def end_cut(k, north):
    g = Z[k]; c = np.array(coords_of(g)); m = c[c[:, 1].argmax() if north else c[:, 1].argmin()]
    t = shore_dir([g], m); return (m - t * 400 if north else m + t * 400), t
top_cut, bot_cut = end_cut(order[0], True), end_cut(order[-1], False)
# Sand Bay: the beach ends at the headland (Sand Point) in the north: cut across at the northern end of the beach, along the spur.
if order[0] == 'sandbay':
    _c = np.array(coords_of(Z['sandbay'])); _m = _c[_c[:, 1].argmax()]
    top_cut = (np.array([_m[0], _m[1] + 15]), np.array([0., -1.]))
bands = {}
for i, k in enumerate(order):
    up = top_cut if i == 0 else cuts[i - 1]; down = bot_cut if i == len(order) - 1 else cuts[i]
    bands[k] = side(up[0], up[1], 1).intersection(side(down[0], down[1], -1))
# Sand Bay: the beach stops just south of the Beach Road car park, where the main sand ends (beyond it is rocky, not a beach).
if 'sandbay' in Z and bands.get('sandbay') is not None:
    _pk = _el.get(('way', 438032681))
    if _pk and _pk.get('geometry'):
        _py = [to_m(q['lon'], q['lat']) for q in _pk['geometry']]
        _m = np.array(min(_py, key=lambda q: q[1])) - np.array([0, 25])
        _t = shore_dir([Z['sandbay']], _m)
        _keep = side(_m, _t, -1)   # the north side of the cut stays
        Z['sandbay'] = Z['sandbay'].intersection(_keep).buffer(0)
        bands['sandbay'] = bands['sandbay'].intersection(_keep)
        res['zones']['sandbay']['geom'] = json.loads(json.dumps(mapping(transform(to_ll, Z['sandbay'].simplify(1.5)))), parse_float=lambda s: round(float(s), 5))
        print('Sand Bay cut south of the car park')
LOW0 = next((unary_union([transform(to_m, l) for l in getattr(shape(d['geom']), 'geoms', [shape(d['geom'])])]) for d in res.get('depth', []) if d['m'] == 0), None)
ext = {}
for k, reg in bands.items():
    if k == 'marine' or reg is None: continue  # the lake has its own water
    area = inter.intersection(reg)
    # the map's 'Lowest tide' line is EMODnet's 0 m depth line, which sits nearer the shore than the sea edge in the tide
    # data. Stop at it: cut along it and keep the pieces on the shore side (near the stretch itself).
    if LOW0 is not None and not area.is_empty:
        cut = area.difference(LOW0.buffer(3))
        area = unary_union([p for p in getattr(cut, 'geoms', [cut]) if p.distance(Z[k]) < 60])
    keep = [p for p in getattr(area, 'geoms', [area]) if p.geom_type == 'Polygon' and p.area > 3000]
    if not keep: continue
    g = unary_union(keep).simplify(8)
    ext[k] = json.loads(json.dumps(mapping(transform(to_ll, g))), parse_float=lambda s: round(float(s), 5))
    print(k, round(g.area / 1e4, 1), 'ha')
res['ext'] = ext
# One label per stretch, in the middle of the stretch (by latitude) and, across the width of the whole shape (beach plus
# the ground down to low water), a third of the way out from the shore (the east end): near the shore, where people look.
whole = {}
for k in Z:
    g = Z[k] if k not in ext else unary_union([Z[k], transform(to_m, shape(ext[k]))]).buffer(4).buffer(-4)
    whole[k] = g
res['whole'] = {k: json.loads(json.dumps(mapping(transform(to_ll, g))), parse_float=lambda s: round(float(s), 5)) for k, g in whole.items() if k in ext}
labels = {}
for k, g in whole.items():
    minx, miny, maxx, maxy = Z[k].bounds
    best = None
    for dy in (0, 60, -60, 120, -120, 200, -200, 300, -300):
        y = (miny + maxy) / 2 + dy
        seg = g.intersection(LineString([(g.bounds[0] - 10, y), (g.bounds[2] + 10, y)]))
        parts = [q for q in getattr(seg, 'geoms', [seg]) if q.geom_type == 'LineString' and q.length > 8]
        if parts:
            q = max(parts, key=lambda a: a.length); c = q.interpolate(.7, normalized=True)  # x grows eastwards, so .7 is nearer the shore
            if g.contains(c): best = c; break
    if best is None: best = g.representative_point()
    labels[k] = [[round(v, 5) for v in to_ll(best.x, best.y)]]
res['labels'] = labels
res['muddy'] = {k: round(g.intersection(MUD).area / g.area, 2) for k, g in whole.items() if g.area and g.intersection(MUD).area / g.area >= .1}
print('muddy', res['muddy'])
print({k: len(v) for k, v in labels.items()})
json.dump(res, open(zp, 'w'), separators=(',', ':'))
