"""Apply hand edits from the temporary zone editor (data/zone-edits.json) to data/zones.json.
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
    p = [fwd(*q) for q in op['p']]
    return (LineString(p) if len(p) > 1 else Point(p[0])).buffer(op['r'], 12)
for op in ops:
    s = stroke(op); z = op['z']
    if op['m'] == 'a':
        cur[z] = cur[z].union(s)
        for i in cur:
            if i != z: cur[i] = cur[i].difference(s)
    elif op['m'] == 'e': cur[z] = cur[z].difference(s)
    else: sys.exit('vertex ops need the vertex pass: not needed for these edits yet')
for i, g in cur.items():
    if g.symmetric_difference(orig[i]).area < 1: continue
    g = make_valid(g).buffer(.3).buffer(-.3).simplify(.15)
    out = mapping(transform(inv, g)); out = json.loads(json.dumps(out))
    d['zones'][i]['geom'] = out
    for k in ('whole', 'ext'):
        if d.get(k): d[k].pop(i, None)
    print('edited', i, round(g.area), 'm2 (was', round(orig[i].area), ')')
json.dump(d, open(Z, 'w'), separators=(',', ':'))
