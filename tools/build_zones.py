import json, sys
from shapely.geometry import Polygon, LineString, box, mapping, MultiPolygon, MultiLineString, Point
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
# close the gaps between the mapped upper beach and the strip along the shore once,
# for all of Burnham, before cutting it into areas, so neighbouring areas meet exactly
bur = transform(to_ll, transform(to_m, bur).buffer(45).buffer(-45))
# Stretches are cut from each run of beach at the landmark the council names
# (Grand Pier, Royal Sands, Maddocks Slade, the Pavilion, the Jetty). Each cut is a
# straight line at right angles to the shore where the landmark meets it (the Grand
# Pier break runs along the pier itself), so the
# breaks run straight down the beach instead of along a line of latitude.
cm_lines = list(getattr(cm, 'geoms', [cm]))
def cut_at(lat, near_lon):
    # the point on the coastline at this latitude, closest to the beach
    lat_m = transform(to_m, LineString([(-3.2, lat), (-2.8, lat)]))
    hits = cm.intersection(lat_m)
    pts = [p for p in getattr(hits, 'geoms', [hits]) if p.geom_type == 'Point']
    ref = transform(to_m, Point(near_lon, lat))
    q = min(pts, key=lambda p: p.distance(ref)) if pts else ref
    ln = min(cm_lines, key=lambda l: l.distance(q)); dq = ln.project(q)
    a, b = ln.interpolate(max(dq - 150, 0)), ln.interpolate(min(dq + 150, ln.length))
    tx, ty = b.x - a.x, b.y - a.y; n = (tx * tx + ty * ty) ** .5; tx, ty = tx / n, ty / n
    nx, ny = -ty, tx  # at right angles to the shore
    return LineString([(q.x - nx * 4000, q.y - ny * 4000), (q.x + nx * 4000, q.y + ny * 4000)])
def north_of(line):
    cs = list(line.coords)
    if cs[0][0] > cs[-1][0]: cs = cs[::-1]
    return Polygon(cs + [(cs[-1][0], cs[-1][1] + 30000), (cs[0][0], cs[0][1] + 30000)])
def piece(chain, s_cut, n_cut, s_lat, n_lat):
    g = transform(to_m, band(chain, s_lat, n_lat))
    if s_cut is not None: g = g.intersection(north_of(s_cut))
    if n_cut is not None: g = g.difference(north_of(n_cut))
    return transform(to_ll, g)
C = {k: cut_at(lat, lon) for k, (lat, lon) in {
    'grandpier': (51.3478, -2.983), 'royalsands': (51.3345, -2.985),
    'maddocks': (51.2419, -2.999), 'pavilion': (51.2371, -2.999), 'jetty': (51.2343, -3.000)}.items()}
# The Grand Pier is mapped as an area: break along its middle, in the pier's own direction.
gp = transform(to_m, way_poly(30751432))
r = list(gp.minimum_rotated_rectangle.exterior.coords)
e1, e2 = (r[0], r[1]), (r[1], r[2])
ax = max((e1, e2), key=lambda e: (e[1][0] - e[0][0]) ** 2 + (e[1][1] - e[0][1]) ** 2)
ux, uy = ax[1][0] - ax[0][0], ax[1][1] - ax[0][1]; n = (ux * ux + uy * uy) ** .5; ux, uy = ux / n, uy / n
if ux < 0: ux, uy = -ux, -uy
c = gp.minimum_rotated_rectangle.centroid
C['grandpier'] = LineString([(c.x - ux * 4000, c.y - uy * 4000), (c.x + ux * 4000, c.y + uy * 4000)])
# Burnham's jetty is mapped as the emergency-access way that runs out along it
# (way 893658630): break along that line.
jt = E.get(('way', 893658630)); jetty_ll = None
if jt:
    a_ = transform(to_m, Point(jt['geometry'][0]['lon'], jt['geometry'][0]['lat']))
    b_ = transform(to_m, Point(jt['geometry'][-1]['lon'], jt['geometry'][-1]['lat']))
    ux, uy = b_.x - a_.x, b_.y - a_.y; n = (ux * ux + uy * uy) ** .5; ux, uy = ux / n, uy / n
    jm = [tuple(transform(to_m, Point(p['lon'], p['lat'])).coords[0]) for p in jt['geometry']]
    # follow the jetty's own bends, carried on straight past both ends
    C['jetty'] = LineString([(a_.x - ux * 4000, a_.y - uy * 4000)] + jm + [(b_.x + ux * 4000, b_.y + uy * 4000)])
    jetty_ll = [[round(p['lon'], 6), round(p['lat'], 6)] for p in jt['geometry']]
else: print('jetty way missing, using a cut at right angles to the shore')
# Burnham's runs: the mapped Berrow beach joined to the strip along the shore
south = unary_union([berrow, bur])
Z = {
 'sandbay': rel_poly(544562),
 'marine': unary_union([rel_poly(9197522), way_poly(661613455)]),
 'north': piece(weston, C['grandpier'], None, 51.30, 51.36),
 'main': piece(weston, C['royalsands'], C['grandpier'], 51.30, 51.36),
 'uphill': piece(weston, None, C['royalsands'], 51.30, 51.36),
 'brean': piece(south, C['maddocks'], None, 51.20, 51.33),
 'b3': piece(south, C['pavilion'], C['maddocks'], 51.20, 51.33),
 'b1': piece(south, C['jetty'], C['pavilion'], 51.20, 51.33),
 'b2': piece(south, None, C['jetty'], 51.2270, 51.33),
}
# the light seams drawn where two stretches meet
seams = []
for chain, cuts in ((weston, ('grandpier', 'royalsands')), (south, ('maddocks', 'pavilion', 'jetty'))):
    cg = transform(to_m, chain)
    for k in cuts:
        sg = C[k].intersection(cg)
        seams += [l for l in getattr(sg, 'geoms', [sg]) if l.geom_type == 'LineString']
# Car parks on the sand (Weston's Clifton Sands, Royal Sands and Uphill beach car
# parks) are cut out of the stretches: they're for cars, not dog walking. Brean is
# left alone, as its whole beach is mapped as parking.
sand_parks = []
for e in d['elements']:
    t = e.get('tags', {})
    if e['type'] == 'way' and t.get('amenity') == 'parking' and e.get('geometry'):
        try: pg = way_poly(e['id'])
        except Exception: continue
        if pg.geom_type == 'Polygon' and pg.area > 0: sand_parks.append(pg)
sand_parks = unary_union(sand_parks)
for k in ('north', 'main', 'uphill', 'b3', 'b1', 'b2', 'sandbay'):
    before = transform(to_m, Z[k]).area
    Z[k] = Z[k].difference(sand_parks)
    cut = before - transform(to_m, Z[k]).area
    if cut > 50: print('car parks cut from', k, round(cut), 'm2')
res = {'zones': {}}
for k, g in Z.items():
    gm = transform(to_m, g)
    if k in ('b3', 'b1', 'b2'):
        # drop slivers (the gaps were closed on the whole of Burnham above)
        gm = unary_union([p for p in getattr(gm, 'geoms', [gm]) if p.area > 500])
    if k in ('brean', 'north', 'main', 'uphill'):
        gm = unary_union([p for p in getattr(gm, 'geoms', [gm]) if p.area > 500])
    # length along the shore: north-south extent is a fair proxy on this coast
    minx, miny, maxx, maxy = gm.bounds
    km = round(max(maxy - miny, 1) / 1000, 1) if k not in ('sandbay',) else round(gm.convex_hull.exterior.length / 2000, 1)
    gm = orient(gm, 1.0) if gm.geom_type == 'Polygon' else MultiPolygon([orient(p, 1.0) for p in gm.geoms])
    gs = transform(to_ll, gm.simplify(3))
    m = json.loads(json.dumps(mapping(gs)), parse_float=lambda s: round(float(s), 5))
    res['zones'][k] = {'km': km, 'geom': m}
    print(k, gs.geom_type, round(gm.area / 1e4, 1), 'ha', km, 'km')
# Promenades, drawn as on-lead lines. Weston: OSM's "The Promenade". Burnham: the
# seafront footway along the Esplanade road (its lead rule is unconfirmed, so the
# page draws it as unconfirmed). Footways within 20 m of the road for most of their
# length count; crossings and stubs don't.
def ways(f):
    for e in d['elements']:
        if e['type'] == 'way' and f(e.get('tags', {})):
            yield e, transform(to_m, LineString([(p['lon'], p['lat']) for p in e['geometry']]))
def esplanade(s_, n_):
    road = unary_union([ln for e, ln in ways(lambda t: t.get('highway') and t.get('name') == 'Esplanade') if s_ <= e['geometry'][0]['lat'] <= n_])
    near = road.buffer(20)
    return [ln for e, ln in ways(lambda t: t.get('highway') in ('footway', 'pedestrian', 'path') and t.get('footway') != 'crossing')
            if ln.length > 30 and s_ <= e['geometry'][0]['lat'] <= n_ and ln.intersection(near).length > .7 * ln.length]
res['proms'] = {}
for k, parts in (('weston', [ln for e, ln in ways(lambda t: t.get('name') == 'The Promenade' and t.get('highway'))]),
                 ('burnham', esplanade(51.2270, 51.2425))):
    if not parts: continue
    # a closed way is a paved area (Weston's promenade is mapped as one): keep it as a polygon
    if all(l.is_ring for l in parts):
        g = unary_union([Polygon(l.coords).buffer(0) for l in parts]).simplify(1)
        print('prom', k, 'area', round(g.area), 'm2')
    else:
        u = unary_union(parts)
        g = linemerge(u) if u.geom_type == 'MultiLineString' else u
        g = MultiLineString([l.simplify(1.5) for l in getattr(g, 'geoms', [g]) if l.length > 20])
        print('prom', k, len(g.geoms), 'pieces', round(g.length / 1000, 2), 'km')
    res['proms'][k] = json.loads(json.dumps(mapping(transform(to_ll, g))), parse_float=lambda s: round(float(s), 6))
# Getting there and getting on the sand: car parks, bus stops and access points
# (slipways, steps down to the beach, gates and entrances), as points.
from shapely.geometry import Point
shore_m = transform(to_m, unary_union(list(Z.values()) + [weston, berrow]))
def pt_of(e):
    if e['type'] == 'node': return Point(e['lon'], e['lat'])
    if 'geometry' in e and e['geometry']:
        g = LineString([(p['lon'], p['lat']) for p in e['geometry']]) if len(e['geometry']) > 1 else Point(e['geometry'][0]['lon'], e['geometry'][0]['lat'])
        return g.centroid if g.geom_type == 'LineString' and not g.is_ring else (Polygon(g.coords).centroid if g.geom_type == 'LineString' else g)
    if 'bounds' in e: b = e['bounds']; return Point((b['minlon'] + b['maxlon']) / 2, (b['minlat'] + b['maxlat']) / 2)
feats = []
for e in d['elements']:
    t = e.get('tags', {}); kind = None
    if t.get('amenity') == 'parking' and t.get('access', 'yes') not in ('private', 'no', 'customers') and t.get('parking') not in ('street_side', 'lane', 'on_kerb', 'half_on_kerb', 'garage_boxes'): kind = 'parking'
    elif t.get('highway') == 'bus_stop': kind = 'bus'
    elif t.get('leisure') == 'slipway' or t.get('highway') == 'steps' or t.get('barrier') in ('gate', 'entrance') or t.get('entrance'): kind = 'access'
    if not kind: continue
    if kind == 'access' and e['type'] == 'way' and t.get('highway') == 'steps':
        ln = transform(to_m, LineString([(p['lon'], p['lat']) for p in e['geometry']]))
        if ln.distance(shore_m) > 40: continue
        a_, b_ = Point(ln.coords[0]), Point(ln.coords[-1])
        pm = a_ if a_.distance(shore_m) < b_.distance(shore_m) else b_   # the end on the beach side
    else:
        pll = pt_of(e)
        if pll is None: continue
        pm = transform(to_m, pll)
        lim = {'parking': 800, 'bus': 800, 'access': 60}[kind]
        if pm.distance(shore_m) > lim: continue
    pl = transform(to_ll, pm)
    feats.append({'type': 'Feature', 'properties': {'k': kind, 'n': t.get('name', '')}, 'geometry': {'type': 'Point', 'coordinates': [round(pl.x, 6), round(pl.y, 6)]}})
res['places'] = {'type': 'FeatureCollection', 'features': feats}
from collections import Counter
print('places', Counter(f['properties']['k'] for f in feats))
# Tidal mud flats, drawn dotted under the beaches.
mud = []
for e in d['elements']:
    if e.get('tags', {}).get('wetland') != 'tidalflat': continue
    try: mud.append(way_poly(e['id']) if e['type'] == 'way' else rel_poly(e['id']))
    except Exception as ex: print('skip mud', e['type'], e['id'], ex)
if mud:
    mm = transform(to_m, unary_union(mud)).simplify(8)
    res['mud'] = json.loads(json.dumps(mapping(transform(to_ll, mm))), parse_float=lambda s: round(float(s), 5))
# Depth lines from EMODnet's seabed grid (data/bathy.tif, fetched by the "Fetch
# seabed depths" workflow). Heights are metres above Lowest Astronomical Tide (LAT),
# so the 0 m line is where the beach and mud stop drying out at the lowest tides,
# and -2 / -5 m is the depth of water there at the lowest tides. The grid is about
# 115 m, so the lines are a rough guide, smoothed a little. Drawn solid, dashed,
# dotted as in style option B.
import numpy as np, tifffile, shapely
from shapely.geometry import Point
from shapely.ops import nearest_points
from skimage.measure import find_contours
from scipy.ndimage import gaussian_filter, zoom
tf = tifffile.TiffFile('data/bathy.tif')
grid = tf.asarray().astype('float64')
mt = tf.pages[0].tags[34264].value  # ModelTransformation: lon = x0 + col * sx, lat = y0 - row * sy
sx, x0, sy, y0 = mt[0], mt[3], -mt[5], mt[7]
up = 3  # resample to ~38 m cells before contouring, for smoother lines
gz = gaussian_filter(zoom(grid, up, order=3), 1.2)
# scipy's zoom maps output index i to input index i * (n - 1) / (N - 1)
ky, kx = (grid.shape[0] - 1) / (gz.shape[0] - 1), (grid.shape[1] - 1) / (gz.shape[1] - 1)
res['depth'] = []
for lvl in (0, -2, -5):
    keep = []
    for c in find_contours(gz, lvl):
        # pixel centres: row r, col c -> lat/lon
        ll = [(x0 + (cc * kx + .5) * sx, y0 - (rr * ky + .5) * sy) for rr, cc in c]
        ln = transform(to_m, LineString(ll))
        if ln.length < 600: continue
        # small closed loops are dips in the grid (pools on the beach), not the sea's edge
        if ln.is_ring and ln.length < 3000: continue
        keep.append(ln.simplify(6))
    g = transform(to_ll, MultiLineString(keep))
    res['depth'].append({'m': -lvl, 'geom': json.loads(json.dumps(mapping(g)), parse_float=lambda s: round(float(s), 5))})
    print('depth', lvl, len(keep), 'lines', round(sum(l.length for l in keep) / 1000, 1), 'km')
# High-tide line: the OSM coastline, which by OSM convention is the mean high-water
# line at spring tides, kept only within 2 km of our stretches so it can be labelled.
near_z = unary_union([transform(to_m, g).buffer(2000) for g in Z.values()])
hw = cm.intersection(near_z).simplify(3)
hw = [l for l in getattr(hw, 'geoms', [hw]) if l.geom_type == 'LineString' and l.length > 50]
res['highwater'] = json.loads(json.dumps(mapping(transform(to_ll, MultiLineString(hw)))), parse_float=lambda s: round(float(s), 6))
print('high water', len(hw), 'lines', round(sum(l.length for l in hw) / 1000, 1), 'km')
# Water labels: bay names from OSM (natural=bay near the coast, not inland reservoir
# bays). The OSM "Bristol Channel" shape's centre is far to the west, so its label
# goes at the deepest point of our depth grid within ~1 km of a spot off Brean Down,
# so it shows in the opening view.
wl = []
for e in d['elements']:
    t = e.get('tags', {})
    if t.get('natural') != 'bay' or not t.get('name') or t['name'] == 'Bristol Channel': continue
    c = e.get('center') or {'lat': e.get('lat'), 'lon': e.get('lon')}
    if c['lat'] is None: continue
    pm = transform(to_m, Point(c['lon'], c['lat']))
    if pm.distance(cm) > 1500: continue
    # only the main bays, as in the mockups; the small coves crowd the beaches
    if t['name'] not in ('Weston Bay', 'Sand Bay', 'Bridgwater Bay'): continue
    big = True
    wl.append({'type': 'Feature', 'properties': {'n': t['name'], 'r': 1 if big else 2}, 'geometry': {'type': 'Point', 'coordinates': [round(c['lon'], 5), round(c['lat'], 5)]}})
r0, c0 = int((y0 - 51.31) / sy), int((-3.08 - x0) / sx)
win = grid[r0 - 10:r0 + 10, c0 - 10:c0 + 10]
rr, cc = np.unravel_index(np.argmin(win), win.shape)
wl.append({'type': 'Feature', 'properties': {'n': 'Bristol Channel', 'r': 0}, 'geometry': {'type': 'Point', 'coordinates': [round(x0 + (c0 - 10 + cc + .5) * sx, 4), round(y0 - (r0 - 10 + rr + .5) * sy, 4)]}})
res['waterlabels'] = {'type': 'FeatureCollection', 'features': wl}
print('water labels', [(f['properties']['n'], f['properties']['r']) for f in wl])
# Hazard markers sit on the OSM mud flats in each area: the point of the mud
# nearest the middle of the area's beach, so the marker is in view with the beach.
res['hazards'] = {}
if mud:
    mud_m = transform(to_m, unary_union(mud))
    for hid, s_, n_, beach in (('weston-mud', 51.325, 51.36, Z['main']), ('berrow-mud', 51.245, 51.30, Z['brean']), ('burnham-mud', 51.227, 51.2425, Z['b1'])):
        part = mud_m.intersection(transform(to_m, box(-3.2, s_, -2.8, n_)))
        if part.is_empty: print('no mud for', hid); continue
        c = transform(to_m, beach).centroid
        q = nearest_points(part.buffer(-450) if not part.buffer(-450).is_empty else part, c)[0]
        ll = transform(to_ll, q)
        res['hazards'][hid] = [round(ll.x, 5), round(ll.y, 5)]
    print('hazards', res['hazards'])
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

# Where the sea reaches at each tide height, for the tide layer: every 0.5 m from
# 0 to 13.5 m above chart datum (LAT, the datum of both the EMODnet grid and the
# tide predictions in data/tides.json). It's the part of the sea (seaward of the
# OSM coastline) where the smoothed seabed grid is below that height, so like the
# depth lines it's a rough guide: about 115 m detail, and less exact on the flat mud.
# For each stretch we also keep the share of its area under water at each height.
sea_face = [f for f in polygonize(unary_union([coast.intersection(box(-3.12, 51.20, -2.90, 51.40)), box(-3.12, 51.20, -2.90, 51.40).boundary]))
            if f.contains(Point(-3.1, 51.3))][0]
# OSM's coastline runs along the bottom of some beaches (Brean and Berrow, Sand Bay), so
# the beaches and mud flats we draw can get wet too, wherever the seabed grid says so.
sea_m = unary_union([transform(to_m, sea_face), mm] + [transform(to_m, g) for g in Z.values()]).intersection(focus.buffer(2500))
# Along the shore the grid has a trench two or three cells wide, at about 0 m, where EMODnet
# joins the sea to the land. Left in, it would let the sea in along the top of the beach
# before the mud below it. Within ~350 m of the OSM coastline, any cell more than 4 m below
# most of its neighbours (the 75th percentile of a 5x5 block) takes that neighbours' value;
# twice, for the wider bits. Then the same upsampling and smoothing as the depth lines.
from scipy.ndimage import percentile_filter
rows, cols = np.mgrid[0:grid.shape[0], 0:grid.shape[1]]
cx, cy = to_m(x0 + (cols + .5) * sx, y0 - (rows + .5) * sy)
near_coast = shapely.distance(shapely.points(cx.ravel(), cy.ravel()), cm).reshape(grid.shape) < 350
gfix = grid.copy()
for _ in range(2):
    p75 = percentile_filter(gfix, 75, size=5)
    gfix = np.where(near_coast & (gfix < p75 - 4), p75, gfix)
gt = gaussian_filter(zoom(gfix, up, order=3), 1.2)
open_sea = transform(to_m, Point(-3.05, 51.30)).buffer(300)  # always under water, inside our area
ll_of = lambda rr, cc: (x0 + (cc * kx + .5) * sx, y0 - (rr * ky + .5) * sy)
# With the Environment Agency's LiDAR (data/lidar.npz: 5 m cells, metres above Ordnance Datum
# Newlyn, made by tools/fetch_lidar.py) the beach and foreshore are mapped far more finely than
# by EMODnet's 115 m grid. Chart datum at Hinkley is 5.90 m below ODN (NOC datum page), so
# chart-datum height = ODN + 5.90. The LiDAR is used wherever it has data (the beach and the sand
# and mud the sea had left at survey time) and EMODnet fills the rest, both on one 5 m grid.
import os
LIDAR = os.path.exists('data/lidar.npz')
if LIDAR:
    from scipy.ndimage import map_coordinates, label
    from skimage.morphology import remove_small_holes
    Lz = np.load('data/lidar.npz'); lz, lx0, ly1 = Lz['z'], int(Lz['x0']), int(Lz['y1'])
    fb = focus.buffer(2600).bounds
    GX0, GY1 = int(fb[0] // 5 * 5), int(fb[3] // 5 * 5 + 5)
    GW, GH = int((fb[2] - GX0) // 5 + 1), int((GY1 - fb[1]) // 5 + 1)
    gx = GX0 + (np.arange(GW) + .5) * 5; gy = GY1 - (np.arange(GH) + .5) * 5
    to_ll_arr = Transformer.from_crs(27700, 4326, always_xy=True).transform
    H = np.empty((GH, GW), dtype='float32')
    for r0 in range(0, GH, 400):  # EMODnet at each cell centre, bilinear from the filtered, upsampled grid
        X, Y = np.meshgrid(gx, gy[r0:r0 + 400]); lon, lat = to_ll_arr(X, Y)
        H[r0:r0 + 400] = map_coordinates(gt, [((y0 - lat) / sy - .5) / ky, ((lon - x0) / sx - .5) / kx], order=1, mode='nearest')
    ro, co = (ly1 - GY1) // 5, (GX0 - lx0) // 5  # LiDAR over the top
    a0, b0, a1, b1 = max(0, -ro), max(0, -co), min(GH, lz.shape[0] - ro), min(GW, lz.shape[1] - co)
    sub = lz[ro + a0:ro + a1, co + b0:co + b1]
    view = H[a0:a1, b0:b1]; view[sub > -32768] = sub[sub > -32768].astype('float32') / 100 + 5.90
    H = gaussian_filter(H, 1.0)
    seed = np.unravel_index(np.argmin(H), H.shape)  # the deepest cell, always open sea
    print('LiDAR grid', H.shape, 'LiDAR cells', int((sub > -32768).sum()))
    def under_lidar(h):
        wetm = label(H < h)[0]; wetm = wetm == wetm[seed]  # only water joined to the open sea
        wetm = remove_small_holes(wetm, 1200)  # dry specks in the sea under 3 ha
        sm = gaussian_filter(wetm.astype('float32'), 1.5)
        pad = np.pad(sm, 1, constant_values=0)
        lines = [LineString([(GX0 + (c - 1 + .5) * 5, GY1 - (r - 1 + .5) * 5) for r, c in ct]) for ct in find_contours(pad, .5) if len(ct) > 3]
        wet = []
        for f in polygonize(unary_union(lines)):
            p = f.representative_point(); r_, c_ = int((GY1 - p.y) // 5), int((p.x - GX0) // 5)
            if 0 <= r_ < GH and 0 <= c_ < GW and sm[r_, c_] > .5: wet.append(f)
        w = unary_union(wet).buffer(0).intersection(sea_m)
        keep = [Polygon(p.exterior, [i for i in p.interiors if Polygon(i).area >= 30000]) for p in getattr(w, 'geoms', [w]) if p.geom_type == 'Polygon']
        return unary_union(keep).simplify(8)
def under_emodnet(h):
    pad = np.pad(gt, 1, constant_values=99)  # closes every contour at the grid's edge
    lines = [transform(to_m, LineString([ll_of(r - 1, c - 1) for r, c in ct])) for ct in find_contours(pad, h) if len(ct) > 2]
    faces = polygonize(unary_union(lines))
    wet = []
    for f in faces:
        p = transform(to_ll, f.representative_point())
        rr = (y0 - p.y) / sy - .5; cc = (p.x - x0) / sx - .5
        r_, c_ = int(round(rr / ky)), int(round(cc / kx))
        if 0 <= r_ < gt.shape[0] and 0 <= c_ < gt.shape[1] and gt[r_, c_] < h: wet.append(f)
    w = unary_union(wet).buffer(0).intersection(sea_m)
    # keep only water joined to the open sea (pools cut off on the beach don't fill from the sea),
    # and drop specks of dry ground in the sea (grid noise), under ~3 ha
    keep = []
    for p in getattr(w, 'geoms', [w]):
        if p.geom_type != 'Polygon' or not p.intersects(open_sea): continue
        keep.append(Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area >= 30000]))
    return unary_union(keep).simplify(12)
under = under_lidar if LIDAR else under_emodnet
tide = {'step': .5, 'levels': [], 'edges': [], 'cover': {k: [] for k in Z}}
sea_in = sea_m.buffer(-25)  # the water's edge, leaving out where the water area is only cut off by the coastline or the edge of our data
zm = {k: transform(to_m, g) for k, g in Z.items()}
for i in range(28):
    h = i * .5
    w = under(h)
    # snap to a ~10 m grid in a way that keeps the shapes valid (plain rounding made rings cross,
    # and the map then filled the wrong parts)
    tide['levels'].append(mapping(shapely.set_precision(transform(to_ll, w), 1e-4)))
    e = w.boundary.intersection(sea_in) if not w.is_empty else LineString()
    e = [l for l in getattr(e, 'geoms', [e]) if l.geom_type == 'LineString' and l.length > 150]
    tide['edges'].append(json.loads(json.dumps(mapping(transform(to_ll, MultiLineString(e)))), parse_float=lambda s: round(float(s), 4)))
    for k, g in zm.items(): tide['cover'][k].append(round(g.intersection(w).area / g.area, 2))
# a separate file, data/tide-water.json, so the map can draw the beaches before it loads
json.dump(tide, open(out.replace('zones.json', 'tide-water.json'), 'w'), separators=(',', ':'))
print('tide water', len(json.dumps(tide, separators=(',', ':'))), 'bytes;', {k: v[::4] for k, v in tide['cover'].items()})
res['jetty'] = jetty_ll
res['seams'] = json.loads(json.dumps(mapping(transform(to_ll, MultiLineString(seams)))), parse_float=lambda s: round(float(s), 6))
json.dump(res, open(out, 'w'), separators=(',', ':'))
print('bytes', len(json.dumps(res, separators=(',', ':'))))
