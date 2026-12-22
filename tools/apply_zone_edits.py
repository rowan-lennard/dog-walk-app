"""Apply hand edits from the temporary zone editor (data/zone-edits.json) to data/zones.json.
Order after a rebuild: build_zones.py, build_reach.py, this script, tools/find_zone_errors.py.
Run AFTER tools/build_reach.py (a rebuild would otherwise undo them). Idempotent only on a fresh build:
re-running on an already edited file just unions the same strokes again, which changes nothing.
Op kinds: a = draw (adds to stretch z, cuts from the others), e = erase, v = move a corner, x = delete a corner, n = add a corner."""
import json, math, sys
from shapely.geometry import shape, mapping, LineString, Point
from shapely.ops import transform
from shapely.validation import make_valid
import warnings; warnings.simplefilter('ignore')
Z = sys.argv[1] if len(sys.argv) > 1 else 'data/zones.json'
E = sys.argv[2] if len(sys.argv) > 2 else 'data/zone-edits.json'
d = json.load(open(Z)); ops = json.load(open(E))['zoneEdits']
LAT0 = 51.34; K = 111320.0; C = math.cos(math.radians(LAT0))
fwd = lambda x, y, z=None: ((x + 2.95) * K * C, (y - LAT0) * K)
inv = lambda x, y, z=None: (x / (K * C) - 2.95, y / K + LAT0)
cur = {}
for i, z in d['zones'].items():
    g = (d.get('whole') or {}).get(i) or z['geom']; cur[i] = make_valid(transform(fwd, shape(g)))
orig = {i: g for i, g in cur.items()}
def stroke(op):
    if 'g' in op: return make_valid(transform(fwd, shape(op['g'])))
    p = [fwd(*q) for q in op['p']]
    return (LineString(p) if len(p) > 1 else Point(p[0])).buffer(op['r'], 12)
from shapely.geometry import Polygon
from shapely.ops import unary_union
def close(a, b): return math.hypot(a[0] - b[0], a[1] - b[1]) < .6
def rings(g, f):
    ps = [g] if g.geom_type == 'Polygon' else list(g.geoms)
    out = []
    for p in ps:
        if p.geom_type != 'Polygon': continue
        sh = f(list(p.exterior.coords)); ho = [f(list(h.coords)) for h in p.interiors]
        if len(sh) >= 4: out.append(Polygon(sh, [h for h in ho if len(h) >= 4]).buffer(0))
    return unary_union(out)
def vertex(op):
    f = fwd(*op['f']) if 'f' in op else None; t = fwd(*op['t']) if 't' in op else None
    for i in cur:
        if op['m'] == 'v': cur[i] = rings(cur[i], lambda r: [t if close(q, f) else q for q in r])
        elif op['m'] == 'x':
            def dele(r):
                o = [q for q in r[:-1] if not close(q, f)]
                return o + [o[0]] if len(o) >= 3 else r
            cur[i] = rings(cur[i], dele)
        elif op['m'] == 'n':
            def ins(r):
                for k in range(1, len(r)):
                    a, b = r[k - 1], r[k]
                    if LineString([a, b]).distance(Point(t)) < .8 and not close(a, t) and not close(b, t): return r[:k] + [t] + r[k:]
                return r
            cur[i] = rings(cur[i], ins)
for op in ops:
    if op['m'] in ('v', 'x', 'n'): vertex(op); continue
    s = stroke(op); z = op['z']
    if op['m'] == 'a':
        cur[z] = cur[z].union(s)
        for i in cur:
            if i != z: cur[i] = cur[i].difference(s)
    else: cur[z] = cur[z].difference(s)
for i, g in cur.items():
    if g.symmetric_difference(orig[i]).area < 1: continue
    g = make_valid(g).buffer(.3).buffer(-.3).simplify(.15)
    out = mapping(transform(inv, g)); out = json.loads(json.dumps(out))
    d['zones'][i]['geom'] = out
    for k in ('whole', 'ext'):
        if d.get(k): d[k].pop(i, None)
    print('edited', i, round(g.area), 'm2 (was', round(orig[i].area), ')')
json.dump(d, open(Z, 'w'), separators=(',', ':'))
