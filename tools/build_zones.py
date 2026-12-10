import json, sys
from shapely.geometry import Polygon, LineString, box, mapping, MultiPolygon
from shapely.ops import polygonize, unary_union, linemerge
from shapely.geometry.polygon import orient
from pyproj import Transformer
src, out = sys.argv[1], sys.argv[2]
d = json.load(open(src))
E = {(e['type'], e['id']): e for e in d['elements']}
def way_poly(i):
    g = E[('way', i)]['geometry']; return Polygon([(p['lon'], p['lat']) for p in g]).buffer(0)
def rel_poly(i):
    r = E[('relation', i)]
    outer = [LineString([(p['lon'], p['lat']) for p in m['geometry']]) for m in r['members'] if m['type'] == 'way' and m.get('role', 'outer') in ('outer', '')]
    inner = [LineString([(p['lon'], p['lat']) for p in m['geometry']]) for m in r['members'] if m['type'] == 'way' and m.get('role') == 'inner']
    o = unary_union(list(polygonize(unary_union(outer))))
    if inner: o = o.difference(unary_union(list(polygonize(unary_union(inner)))))
    return o.buffer(0)
band = lambda geom, s, n, w=-3.2, e=-2.8: geom.intersection(box(w, s, e, n))
weston = way_poly(355421401)
berrow = way_poly(1375708798)
coast = unary_union([LineString([(p['lon'], p['lat']) for p in e['geometry']]) for e in d['elements'] if e.get('tags', {}).get('natural') == 'coastline'])
# tidal flats near the shore, for Burnham south of the jetty
to_m = Transformer.from_crs(4326, 27700, always_xy=True).transform
to_ll = Transformer.from_crs(27700, 4326, always_xy=True).transform
from shapely.ops import transform
near = transform(to_ll, transform(to_m, coast).buffer(180))
cm = transform(to_m, coast)
seaband = transform(to_ll, unary_union([ln.simplify(2).buffer(-110, single_sided=True).buffer(0) for ln in getattr(cm, 'geoms', [cm]) if ln.bounds[1] < 150500 and ln.bounds[3] > 147000]))
bur = unary_union([berrow, way_poly(227693013), way_poly(682494006), band(seaband, 51.2270, 51.2425, -3.0035, -2.995)])
Z = {
 'sandbay': rel_poly(544562),
 'marine': unary_union([rel_poly(9197522), way_poly(661613455)]),
 'north': band(weston, 51.3478, 51.36),
 'main': band(weston, 51.3345, 51.3478),
 'uphill': band(weston, 51.30, 51.3345),
 'brean': band(berrow, 51.2419, 51.33),
 'b3': band(bur, 51.2371, 51.2419),
 'b1': band(bur, 51.2347, 51.2371),
 'b2': band(bur, 51.2270, 51.2347),
}
res = {'zones': {}}
for k, g in Z.items():
    gm = transform(to_m, g)
    if k in ('b3', 'b1', 'b2'):
        # close the gaps between the mapped upper beach and the strip along the shore,
        # then trim back to the zone's own latitude band
        s_, n_ = {'b3': (51.2371, 51.2419), 'b1': (51.2347, 51.2371), 'b2': (51.2270, 51.2347)}[k]
        gm = gm.buffer(45).buffer(-45).intersection(transform(to_m, box(-3.2, s_, -2.8, n_)))
        gm = unary_union([p for p in getattr(gm, 'geoms', [gm]) if p.area > 500])
    # length along the shore: north-south extent is a fair proxy on this coast
    minx, miny, maxx, maxy = gm.bounds
    km = round(max(maxy - miny, 1) / 1000, 1) if k not in ('sandbay',) else round(gm.convex_hull.exterior.length / 2000, 1)
    gm = orient(gm, 1.0) if gm.geom_type == 'Polygon' else MultiPolygon([orient(p, 1.0) for p in gm.geoms])
    gs = transform(to_ll, gm.simplify(3))
    m = json.loads(json.dumps(mapping(gs)), parse_float=lambda s: round(float(s), 5))
    res['zones'][k] = {'km': km, 'geom': m}
    print(k, gs.geom_type, round(gm.area / 1e4, 1), 'ha', km, 'km')
# Tidal mud flats, drawn dotted under the beaches.
mud = []
for e in d['elements']:
    if e.get('tags', {}).get('wetland') != 'tidalflat': continue
    try: mud.append(way_poly(e['id']) if e['type'] == 'way' else rel_poly(e['id']))
    except Exception as ex: print('skip mud', e['type'], e['id'], ex)
if mud:
    mm = transform(to_m, unary_union(mud)).simplify(8)
    res['mud'] = json.loads(json.dumps(mapping(transform(to_ll, mm))), parse_float=lambda s: round(float(s), 5))
# Coastal band: a lighter strip of land about 500 m deep that fades into inland.
# The sea is drawn over its seaward half.
res['band'] = {}
for k, w in (('near', 500), ('far', 900)):
    b = cm.buffer(w).simplify(15)
    res['band'][k] = json.loads(json.dumps(mapping(transform(to_ll, b))), parse_float=lambda s: round(float(s), 5))
# Mask that fades everything more than ~1.5 km from a covered stretch,
# so the coast stands out and inland areas sit back.
focus = unary_union([transform(to_m, g).buffer(1500) for g in Z.values()]).buffer(500).buffer(-500).simplify(40)
fx0, fy0, fx1, fy1 = focus.bounds
outer = box(fx0 - 60000, fy0 - 60000, fx1 + 60000, fy1 + 60000)
mask = transform(to_ll, outer.difference(focus))
res['mask'] = json.loads(json.dumps(mapping(mask)), parse_float=lambda s: round(float(s), 5))
json.dump(res, open(out, 'w'), separators=(',', ':'))
print('bytes', len(json.dumps(res, separators=(',', ':'))))
