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
    # the plan outline is traced by hand (+/-30 m), so keep only what is sand on the map: the mapped beach (OpenStreetMap) plus
    # the low ground below it, not the grass and paving beside it
    _b = [e for e in json.load(open('data/osm.json'))['elements'] if e['type'] == 'way' and e['id'] == 355421401]
    _beach = Polygon([to_m(q['lon'], q['lat']) for q in _b[0]['geometry']]).buffer(0) if _b else None
    _pm = pm.intersection(_beach.buffer(6)) if _beach is not None else pm
    Z['main'] = unary_union([Z['main'], _pm]).buffer(0).difference(unary_union(parks))
    res['zones']['main']['geom'] = json.loads(json.dumps(mapping(transform(to_ll, Z['main'].simplify(3)))), parse_float=lambda s: round(float(s), 5))
    # share of the stretch under water at each tide height, for the new shape
    for i, lv in enumerate(tide['levels']):
        w = fix(transform(to_m, shape(lv)))
        tide['cover']['main'][i] = round(Z['main'].intersection(w).area / Z['main'].area, 2)
    json.dump(tide, open(tp, 'w'), separators=(',', ':'))
# Not beach: grass and paved areas the base map draws as park or pedestrian area (lawns, the promenade, plazas). The base map
# tiles (data/somerset.pmtiles, zoom 15) are the source. Needs: pip install pmtiles mapbox-vector-tile
def _not_beach():
    import math, gzip
    from pmtiles.reader import Reader, MmapSource
    import mapbox_vector_tile as mvt
    r = Reader(MmapSource(open('data/somerset.pmtiles', 'rb'))); Zm = 15; n = 2 ** Zm
    allz = unary_union(list(Z.values())).buffer(60); lo_, la_, hi_, ha_ = transform(to_ll, allz).bounds
    tx = lambda lon: int((lon + 180) / 360 * n); ty = lambda lat: int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    polys = []; beach = []
    for x in range(tx(lo_), tx(hi_) + 1):
        for y in range(ty(ha_), ty(la_) + 1):
            d = r.get(Zm, x, y)
            if not d: continue
            d = gzip.decompress(d) if d[:2] == b'\x1f\x8b' else d
            lay = mvt.decode(d).get('landuse')
            if not lay: continue
            def pt(c):
                lon = (x + c[0] / lay.get('extent', 4096)) / n * 360 - 180
                lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1 - c[1] / lay.get('extent', 4096)) / n))))
                return to_m(lon, lat)
            for ft in lay['features']:
                _kind = ft['properties'].get('kind')
                if _kind not in ('park', 'pedestrian', 'beach'): continue
                gg = ft['geometry']; rings = gg['coordinates'] if gg['type'] == 'MultiPolygon' else [gg['coordinates']]
                for poly in rings:
                    try: (beach if _kind == 'beach' else polys).append(Polygon([pt(c) for c in poly[0]], [[pt(c) for c in h] for h in poly[1:]]).buffer(0))
                    except Exception: pass
    return (unary_union(polys).buffer(.3) if polys else None), (unary_union(beach) if beach else None)
try: NOTBEACH, TILEBEACH = _not_beach()
except Exception as _ex: NOTBEACH = TILEBEACH = None; print('no base-map tiles for parks:', _ex)
# Zones never run over a road: take the carriageway (centre line, 6 m each side) out of every stretch. Service ways are left
# alone (Burnham's jetty is one, and it is the break between two stretches).
_roads = []
for _e in json.load(open('data/osm.json'))['elements']:
    _t = _e.get('tags', {})
    if _e['type'] == 'way' and _t.get('highway') in ('primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'trunk', 'living_street') and _e.get('geometry') and len(_e['geometry']) > 1:
        _roads.append(LineString([to_m(q['lon'], q['lat']) for q in _e['geometry']]))
from zone_shapes import drawn_roads   # roads as the map draws them (not a wide safety margin); see docs/zone-rules.md
ROADS = drawn_roads(unary_union(list(Z.values())).buffer(100))
if NOTBEACH is not None: ROADS = unary_union([ROADS, NOTBEACH])
# River channels that stay wet at low tide (the Parrett, the Axe mouth) are never part of a zone. Found from the tide data:
# narrow arms of the water that is still there at 1 m above chart datum, cutting into the ground the tide uncovers.
_w1 = fix(transform(to_m, shape(tide['levels'][2])))
CHANNEL = _w1.difference(_w1.buffer(-200).buffer(200))
CHANNEL = unary_union([p for p in getattr(CHANNEL, 'geoms', [CHANNEL]) if p.geom_type == 'Polygon' and p.area > 4000]).buffer(5)
# only south of Uphill (the Axe mouth and the Parrett); further north the same test would catch the bays between the headlands
CHANNEL = CHANNEL.intersection(box(0, 0, 1e7, to_m(-3.0, 51.3265)[1]))
# the Parrett by Burnham is wider (up to ~700 m): a wider test there
_wide = _w1.difference(_w1.buffer(-350).buffer(350))
_wide = unary_union([p for p in getattr(_wide, 'geoms', [_wide]) if p.geom_type == 'Polygon' and p.area > 20000]).buffer(5).intersection(box(0, 0, 1e7, to_m(-3.0, 51.262)[1]))
CHANNEL = unary_union([CHANNEL, _wide])
for _k in list(Z):
    if _k == 'main' and TILEBEACH is not None:   # Weston main: only what the map draws as beach (the traced plan outline is rough)
        _c = Z[_k].intersection(TILEBEACH.buffer(10))
        if _c.area > .5 * Z[_k].area: Z[_k] = _c.buffer(0)
    _g = Z[_k].difference(ROADS).difference(CHANNEL)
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
inter = inter.difference(ROADS).difference(CHANNEL).buffer(0)   # the lower ground never covers a road, park, paved area or river channel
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
# Brean's beach runs up to the foot of Brean Down: carry its north cut 700 m further north so the zone reaches the headland
for i, (m, t) in enumerate(cuts):
    if order[i] == 'uphill' and order[i + 1] == 'brean': cuts[i] = (m - t * 700, t); print('Brean cut moved north to the headland')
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
HIB = hi.boundary.intersection(unary_union(list(Z.values())).buffer(1500))   # the shore near the stretches
# the lake has its own rule; the sand and low ground round it (in front of Knightstone and Birnbeck) follow Weston north beach
if bands.get('marine') is not None and bands.get('north') is not None:
    bands['north'] = unary_union([bands['north'], bands['marine'].intersection(unary_union([Z['marine'], Z['north']]).buffer(700))])
    _dn = cuts[order.index('north')]; bands['north'] = bands['north'].intersection(side(_dn[0], _dn[1], -1))   # never south of the pier line
LOW0 = next((unary_union([transform(to_m, l) for l in getattr(shape(d['geom']), 'geoms', [shape(d['geom'])])]) for d in res.get('depth', []) if d['m'] == 0), None)
ext = {}; extg = {}
for k, reg in bands.items():
    if k == 'marine' or reg is None: continue  # the lake has its own water
    area = inter.intersection(reg)
    # the map's 'Lowest tide' line is EMODnet's 0 m depth line, which sits nearer the shore than the sea edge in the tide
    # data. Stop at it: cut along it and keep the pieces on the shore side (near the stretch itself).
    if LOW0 is not None and not area.is_empty:
        cut = area.difference(LOW0.buffer(3))
        # keep what joins the beach, and any piece of ground that runs up to the shore within the stretch's own band (a sandbank
        # beside the beach that the zone's thin shore strip doesn't touch, like the bay by Birnbeck)
        area = unary_union([p for p in getattr(cut, 'geoms', [cut]) if p.distance(Z[k]) < 60 or (k == 'north' and p.area > 50000 and p.distance(Z[k]) < 900 and p.distance(HIB) < 40)])
    area = area.buffer(15).buffer(-15).intersection(reg)   # close the hairline gaps the 0 m line leaves, so the stretch is one shape
    keep = [p for p in getattr(area, 'geoms', [area]) if p.geom_type == 'Polygon' and p.area > 3000]
    if not keep: continue
    g = unary_union(keep).simplify(8); extg[k] = g
    ext[k] = json.loads(json.dumps(mapping(transform(to_ll, g))), parse_float=lambda s: round(float(s), 5))
    print(k, round(g.area / 1e4, 1), 'ha')
# Zones never overlap. Each stretch's own ground is clipped to its band (the cuts square to the shore, and along the Grand
# Pier), then the lower ground is cut so that it never covers another stretch's ground or an earlier piece of lower ground.
def _poly_geom(g):
    ps = [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 100]
    return unary_union(ps).buffer(0) if ps else None
for k in list(Z):
    if bands.get(k) is not None and k != 'marine':
        _g = _poly_geom(Z[k].intersection(bands[k]))
        if _g is not None and _g.area > .5 * Z[k].area: Z[k] = _g
_seen = None
for k in order:   # whatever still clashes after the clip: the more northerly stretch keeps it
    if _seen is not None:
        _g = _poly_geom(Z[k].difference(_seen))
        if _g is not None: Z[k] = _g
    _seen = Z[k] if _seen is None else unary_union([_seen, Z[k]])
# priority for a clash between lower ground: the stretch whose own ground is nearest keeps it (order north to south)
_taken = unary_union(list(Z.values()))
for k in list(extg):
    g = extg[k].difference(_taken.difference(Z[k])).buffer(0)
    g = _poly_geom(g.difference(Z[k]))
    if g is None or g.area < 3000: del extg[k]; ext.pop(k, None); continue
    extg[k] = g; _taken = unary_union([_taken, g])
    ext[k] = json.loads(json.dumps(mapping(transform(to_ll, g))), parse_float=lambda s: round(float(s), 5))
# fill small holes the cut-outs leave (car parks are bigger than this and stay)
def _fill(g, area=1200, others=None):
    ps = [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon']
    return unary_union([Polygon(p.exterior, [r for r in p.interiors if Polygon(r).area > area or (others is not None and Polygon(r).intersection(others).area > 1)]) for p in ps])
for k in Z:
    Z[k] = _fill(Z[k], others=unary_union([g for j, g in Z.items() if j != k] + list(extg.values())))
    res['zones'][k]['geom'] = json.loads(json.dumps(mapping(transform(to_ll, Z[k]))), parse_float=lambda s: round(float(s), 5))
res['ext'] = ext
# Knightstone causeway to Marine Lake island: a public footpath. Drawn as a promenade-style line (not confirmed whether on lead).
_cw = [[[round(q['lon'], 6), round(q['lat'], 6)] for q in e['geometry']] for e in _osm['elements']
       if e['type'] == 'way' and e.get('tags', {}).get('name') == 'Knightstone Causeway' and e.get('geometry') and len(e['geometry']) > 1]
if _cw: res.setdefault('proms', {})['causeway'] = {'type': 'MultiLineString', 'coordinates': _cw}; print('causeway', len(_cw), 'ways')
# One label per stretch, in the middle of the stretch (by latitude) and, across the width of the whole shape (beach plus
# the ground down to low water), a third of the way out from the shore (the east end): near the shore, where people look.
whole = {}
for k in Z:
    g = Z[k] if k not in ext else _fill(unary_union([Z[k], extg[k]]).buffer(.5).buffer(-.5), others=unary_union([g for j, g in Z.items() if j != k] + [g for j, g in extg.items() if j != k]))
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
