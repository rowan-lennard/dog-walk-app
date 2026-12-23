"""Lists likely mistakes in the zone shapes for the zone editor's error finder: data/zone-errors.json.
Run after build_reach.py and apply_zone_edits.py:   python3 tools/find_zone_errors.py
Kinds: hole (gap inside a zone), gap (unassigned beach between zones), sliver (thin part of a zone),
crossing (zone over a road, pier or building). Roads, piers and buildings are the shapes the base map draws
(data/somerset.pmtiles, zoom 15). Needs: pip install pmtiles mapbox-vector-tile pyproj shapely"""
import json, math, gzip, datetime, warnings
warnings.simplefilter('ignore')
import shapely
from shapely.geometry import shape, mapping, Polygon, LineString, MultiPolygon
from shapely.ops import unary_union, transform
from pyproj import Transformer
from pmtiles.reader import Reader, MmapSource
import mapbox_vector_tile as mvt
to_m = Transformer.from_crs(4326, 27700, always_xy=True).transform
to_ll = Transformer.from_crs(27700, 4326, always_xy=True).transform
fix = lambda g: shapely.make_valid(g).buffer(0)
d = json.load(open('data/zones.json'))
Z = {k: fix(transform(to_m, shape((d.get('whole') or {}).get(k) or v['geom']))) for k, v in d['zones'].items()}
U = unary_union(list(Z.values()))
from zone_shapes import tiles
roads = [(g.buffer(2.5), 'a road') for g, nm in tiles(U, 'roads', ('major_road', 'minor_road'), True)]
piers = [(g, 'a pier') for g, nm in tiles(U, 'landuse', ('pier',))]
for e in json.load(open('data/osm.json'))['elements']:
    if e['type'] == 'way' and e.get('tags', {}).get('man_made') == 'pier' and e.get('geometry') and len(e['geometry']) > 1:
        pts = [to_m(q['lon'], q['lat']) for q in e['geometry']]
        piers.append(((Polygon(pts) if pts[0] == pts[-1] and len(pts) > 3 else LineString(pts).buffer(1.5)).buffer(0), 'a pier'))
blds = [(g, 'a building') for g, nm in tiles(U, 'buildings', ('building',))]
NOT = unary_union([g.buffer(6 if False else 0) for g, _ in roads + piers + blds])
# the build cuts 6 m either side of OSM roads out of every zone on purpose, so those cut-outs are not gaps
_cut = []
for e in json.load(open('data/osm.json'))['elements']:
    t = e.get('tags', {})
    if e['type'] == 'way' and t.get('highway') in ('primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'trunk', 'living_street') and e.get('geometry') and len(e['geometry']) > 1:
        _cut.append(LineString([to_m(q['lon'], q['lat']) for q in e['geometry']]).buffer(7))
NOT = unary_union([NOT] + _cut + [g.buffer(1) for g, _ in tiles(U, 'roads', ('major_road', 'minor_road'), True)])
PARK = unary_union([g for g, _ in tiles(U, 'landuse', ('park', 'pedestrian'))] or [Polygon()])
items = []
def add(kind, g, z, why):
    for p in (g.geoms if hasattr(g, 'geoms') else [g]):
        if p.is_empty or p.geom_type != 'Polygon': continue
        c = p.representative_point(); ll = transform(to_ll, p.simplify(.3))
        items.append({'id': f'{kind}-{round(c.x)}-{round(c.y)}', 't': kind, 'z': z, 'a': round(p.area), 'why': why,
                      'c': [round(v, 6) for v in transform(to_ll, c).coords[0]], 'bb': [round(v, 6) for v in ll.bounds],
                      'g': json.loads(json.dumps(mapping(ll), separators=(',', ':')), parse_float=lambda s: round(float(s), 6))})
def nearest(p, skip=None):
    best, bl = None, 0
    for k, g in Z.items():
        if k == skip: continue
        l = g.buffer(1.5).intersection(p.boundary).length
        if l > bl: best, bl = k, l
    return best
# 1. holes in the union and unassigned notches/bays between zones
gaps = U.buffer(25).buffer(-25).difference(U).difference(NOT.buffer(1)).difference(PARK)
for p in (gaps.geoms if hasattr(gaps, 'geoms') else [gaps]):
    if p.is_empty or p.area < 40 or p.buffer(-1.5).is_empty: continue
    if U.buffer(1.5).intersection(p.boundary).length / p.boundary.length < .6: continue
    z = nearest(p); touch = [k for k, g in Z.items() if g.buffer(1.5).intersects(p)]
    add('gap' if len(touch) > 1 else 'hole', p, z, 'Unassigned beach between zones' if len(touch) > 1 else 'Gap inside a zone')
# 2. thin slivers
for k, g in Z.items():
    thin = g.difference(g.buffer(-3).buffer(3))
    for p in (thin.geoms if hasattr(thin, 'geoms') else [thin]):
        if p.geom_type == 'Polygon' and p.area >= 30 and p.length / math.sqrt(p.area) > 6: add('sliver', p, k, 'Thin sliver of a zone')
# 3. zones over roads, piers, buildings
for k, g in Z.items():
    for shp, nm in roads + piers + blds:
        if not shp.intersects(g): continue
        x = g.intersection(shp)
        if x.area >= 8: add('crossing', x.buffer(.5), k, f'Zone runs over {nm}')
order = {'gap': 0, 'hole': 1, 'crossing': 2, 'sliver': 3}
items = list({i['id']: i for i in items}.values()); items.sort(key=lambda i: (order[i['t']], -i['a']))
json.dump({'made': datetime.date.today().isoformat(), 'items': items}, open('data/zone-errors.json', 'w'), separators=(',', ':'))
import collections; print(len(items), 'items', dict(collections.Counter(i['t'] for i in items)))
