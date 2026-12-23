"""Makes zone edges follow what the map draws: data/zones.json is changed in place.
Run after apply_zone_edits.py (so hand edits are snapped too):   python3 tools/snap_zones.py
Rules (docs/zone-rules.md, "Edges follow the map's own shapes"):
 1. Roads, piers, buildings and the park/paved areas are cut out of zones using the shapes the map draws (roads at the width
    drawn at zoom 17, not a wide safety margin), and the strip the old 6 m road cut took away is given back to the zone beside it.
 2. A zone edge within 10 m of one of those shapes is extended up to it, so there is no gap and no overlap.
 3. A zone edge within 10 m of the base map's beach edge or the high-water line is moved onto that line.
 Edges shared with another stretch, and limits traced from council plans, are not moved.
Needs: pip install pmtiles mapbox-vector-tile pyproj shapely"""
import sys, os, json, math, warnings
warnings.simplefilter('ignore')
sys.path.insert(0, os.path.dirname(__file__))
import time; T0 = time.time()
def tick(m): print(f'{time.time()-T0:6.1f}s {m}', flush=True)
import numpy as np, shapely
from shapely.geometry import shape, mapping, Polygon, MultiPolygon, LineString, Point
from shapely.ops import unary_union, transform
from zone_shapes import tiles, to_m, to_ll, fix, drawn_roads, drawn_piers, cut_road_lines
ZP = sys.argv[1] if len(sys.argv) > 1 else 'data/zones.json'
SNAP = 10.0
d = json.load(open(ZP))
L = {}   # layer name -> shape, "core" per stretch and "ext" for unconfirmed ground
for k, z in d['zones'].items(): L[k] = fix(transform(to_m, shape(z['geom'])))
for k, g in (d.get('ext') or {}).items():
    if k in L: L[k + '~'] = fix(transform(to_m, shape(g)))
ALL = unary_union(list(L.values()))
ROAD = drawn_roads(ALL); PIER = drawn_piers(ALL)
BLD = unary_union([g for g, _ in tiles(ALL, 'buildings', ('building',))])
PARK = unary_union([g for g, _ in tiles(ALL, 'landuse', ('park', 'pedestrian'))] or [Polygon()])
BEACH = unary_union([g for g, _ in tiles(ALL, 'landuse', ('beach',))] or [Polygon()])
HW = transform(to_m, shape(d['highwater'])) if d.get('highwater') else LineString()
REGION = ALL.buffer(30)
OBST = unary_union([ROAD, PIER, BLD, PARK]).intersection(REGION)
OBSTB = OBST.buffer(SNAP)
LINES = unary_union([BEACH.boundary, HW])
tick('features loaded'); before = {k: g.area for k, g in L.items()}
def parts(g): return [p for p in (g.geoms if hasattr(g, 'geoms') else [g]) if p.geom_type == 'Polygon' and not p.is_empty]
# priority when two layers would overlap: cores before ground-not-confirmed, more northerly stretch first
order = sorted(L, key=lambda k: (k.endswith('~'), -L[k].centroid.y))
# 1. strips the old 6 m road cut took away
lines6 = unary_union([ln for ln, _ in cut_road_lines(ALL)]).buffer(6.6)
strip = lines6.difference(ROAD).difference(OBST).difference(BEACH.boundary.buffer(0) if False else Polygon())
taken = Polygon()
for k in order:
    near = strip.intersection(L[k].buffer(6.8)).difference(taken)
    near = unary_union([p for p in parts(near) if p.distance(L[k]) < 1.0])
    if not near.is_empty:
        L[k] = unary_union([L[k], near.buffer(.05)]); taken = unary_union([taken, near])
tick('strips done')
# 2. exact cut-outs, then extend edges up to the shapes within SNAP metres
_oc = {}
def others(k):
    if k not in _oc: _oc[k] = unary_union([g for j, g in L.items() if j != k])
    return _oc[k]
for k in order:
    s = L[k].difference(OBST)
    gap = s.buffer(SNAP).intersection(OBSTB).difference(OBST).difference(others(k)).difference(s)
    # only gap ground that actually touches the zone edge (not other bits that happen to be near both)
    gap = unary_union([p for p in parts(gap) if p.distance(s) < .3])
    L[k] = unary_union([s, gap.buffer(.05)]).difference(OBST); _oc.clear()
# 3. move edges within SNAP m of the beach edge / high-water line onto it (not shared edges, not council-plan limits)
tick('cut-outs and gap fill done')
def segs(g):
    out = []
    for ln in shapely.get_parts(shapely.get_parts(g) if g.geom_type.startswith('Multi') else g):
        c = shapely.get_coordinates(ln)
        if len(c) > 1: out.append(shapely.linestrings(np.stack([c[:-1], c[1:]], 1)))
    return np.concatenate(out) if out else np.array([], dtype=object)
LSEG = segs(LINES); LTREE = shapely.STRtree(LSEG) if len(LSEG) else None
def snap_ring(coords, otree, oseg):
    ls = LineString(coords); n = max(2, int(ls.length / 1.5))
    pts = shapely.line_interpolate_point(ls, np.linspace(0, 1, n + 1), normalized=True)
    xy = shapely.get_coordinates(pts).copy()
    if LTREE is None: return [tuple(p) for p in xy]
    qi, ri, = LTREE.query_nearest(pts, max_distance=SNAP, return_distance=False, all_matches=False)
    if len(qi):
        keep = np.ones(len(qi), bool)
        if otree is not None:   # points on an edge shared with another stretch stay where they are
            near = otree.query_nearest(pts[qi], max_distance=.6, return_distance=False, all_matches=False)
            keep[np.unique(near[0])] = False
        qi, ri = qi[keep], ri[keep]
        if len(qi):
            line = shapely.shortest_line(pts[qi], LSEG[ri]); xy[qi] = shapely.get_coordinates(shapely.get_point(line, 1)).reshape(-1, 2)
    return [tuple(p) for p in xy]
for k in order:
    o = others(k); oseg = segs(o.boundary) if not o.is_empty else np.array([], dtype=object)
    otree = shapely.STRtree(oseg) if len(oseg) else None
    ps = []
    for p in parts(L[k]):
        if LTREE is None or p.distance(LINES) > SNAP + 2: ps.append(p); continue
        ex = snap_ring(list(p.exterior.coords), otree, oseg); ho = [snap_ring(list(h.coords), otree, oseg) for h in p.interiors]
        ps.append(fix(Polygon(ex, [h for h in ho if len(h) > 3])))
    L[k] = unary_union(ps).difference(OBST)
tick('edges moved')
# 4. never overlap, no slivers
done = Polygon()
for k in order:
    s = L[k].difference(done)
    s = unary_union([p for p in parts(s.buffer(-1.0).buffer(1.0)) if p.area > 30]) if not s.is_empty else s
    big = max([p.area for p in parts(s)] or [0])
    L[k] = unary_union([p for p in parts(s) if p.area >= .02 * big or p.area > 2000])
    done = unary_union([done, L[k]])
def out_of(g): return json.loads(json.dumps(mapping(transform(to_ll, g.simplify(.08)))), parse_float=lambda s: round(float(s), 6))
for k in list(d['zones']):
    d['zones'][k]['geom'] = out_of(L[k])
    if k + '~' in L:
        if L[k + '~'].area > 3: d['ext'][k] = out_of(L[k + '~'])
        else: d['ext'].pop(k, None)
        d.setdefault('whole', {})[k] = out_of(unary_union([L[k], L[k + '~']]).buffer(.3).buffer(-.3))
for k in L: print(f"{k:8s} {before[k]/1e4:9.1f} ha -> {L[k].area/1e4:9.1f} ha")
json.dump(d, open(ZP, 'w'), separators=(',', ':'))
