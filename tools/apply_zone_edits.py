"""Writes data/zones.json = the generated zones (data/zones-generated.json, the output of build_zones + build_reach) with the hand
edits from the zone editor (data/zone-edits.json) applied on top. Edits are kept apart from the generated shapes, so a rebuild of
data/zones-generated.json never loses them.
Order after a rebuild: build_zones.py, build_reach.py, this script, tools/find_zone_errors.py.
Run AFTER tools/build_reach.py (a rebuild would otherwise undo them). Idempotent only on a fresh build:
re-running on an already edited file just unions the same strokes again, which changes nothing.
Op kinds: a = draw (adds to stretch z, cuts from the others), e = erase, v = move a corner, x = delete a corner, n = add a corner."""
import json, math, sys
from shapely.geometry import shape, mapping, LineString, Point, Polygon
from shapely.ops import transform, unary_union
from shapely.validation import make_valid
import warnings; warnings.simplefilter('ignore')
G = sys.argv[1] if len(sys.argv) > 1 else 'data/zones-generated.json'
E = sys.argv[2] if len(sys.argv) > 2 else 'data/zone-edits.json'
Z = sys.argv[3] if len(sys.argv) > 3 else 'data/zones.json'
d = json.load(open(G)); ops = json.load(open(E))['zoneEdits']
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
rules = json.load(open('data/rules.json'))['zones']
same = {k for k, v in (rules.items() if isinstance(rules, dict) else [(z['id'], z) for z in rules]) if v.get('ext') == 'same'}
orig_core = {i: make_valid(transform(fwd, shape(z['geom']))) for i, z in d['zones'].items()}
orig_ext = {i: make_valid(transform(fwd, shape(g))) for i, g in (d.get('ext') or {}).items()}
def out_of(g): return json.loads(json.dumps(mapping(transform(inv, make_valid(g).buffer(.3).buffer(-.3).simplify(.15)))))
for i, g in cur.items():
    if g.symmetric_difference(orig[i]).area < 1: continue
    if i in same:
        d['zones'][i]['geom'] = out_of(g)
        for k in ('whole', 'ext'):
            if d.get(k): d[k].pop(i, None)
    else:
        # Stretches whose order doesn't clearly reach the low-water ground keep that ground apart (drawn violet, "not confirmed").
        # Ground that was already core stays core. Ground you add takes the status of the ground it joins: core if it only touches
        # core, otherwise not confirmed (it touches unconfirmed ground, touches both, or touches neither).
        c0, x0 = orig_core[i], orig_ext.get(i, Polygon())
        new = g.difference(c0.union(x0)).buffer(.2).buffer(-.2)
        added_core = [p for p in (new.geoms if hasattr(new, 'geoms') else [new]) if p.geom_type == 'Polygon' and not p.is_empty and p.distance(c0) < 1 and p.distance(x0) >= 1]
        core = g.intersection(c0).union(unary_union(added_core) if added_core else Polygon()); ext = g.difference(core)
        d['zones'][i]['geom'] = out_of(core)
        d.setdefault('ext', {})
        if ext.area > 3: d['ext'][i] = out_of(ext)
        else: d['ext'].pop(i, None)
        d.setdefault('whole', {})[i] = out_of(g)
        nc = sum(p.area for p in added_core); nx = g.difference(core).difference(x0).area
        print(f"  {i}: new ground {round(nc)} m2 joins confirmed ground, {round(nx)} m2 marked not confirmed")
    print('edited', i, round(g.area), 'm2 (was', round(orig[i].area), ')')
json.dump(d, open(Z, 'w'), separators=(',', ':'))
