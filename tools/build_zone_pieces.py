"""Cuts the ground around the zones into small pieces for the zone editor's 'Tap fill' tool: data/zone-pieces.json.
Cut lines are the ones the map draws: roads, piers, buildings, the base map's beach, park and paved areas, the lowest and
highest tide lines (data/tide-water.json) and the high-water line. Pieces that are roads, piers or buildings are left out.
Run after build_reach.py:   python3 tools/build_zone_pieces.py    (needs: pip install pmtiles mapbox-vector-tile pyproj shapely)"""
import sys, os, json, warnings
warnings.simplefilter('ignore')
sys.path.insert(0, os.path.dirname(__file__))
from shapely.geometry import shape, mapping, LineString
from shapely.ops import unary_union, transform, polygonize
from zone_shapes import tiles, to_m, to_ll, fix
d = json.load(open('data/zones.json')); tide = json.load(open('data/tide-water.json'))
Z = {k: fix(transform(to_m, shape((d.get('whole') or {}).get(k) or v['geom']))) for k, v in d['zones'].items()}
U = unary_union(list(Z.values())); REGION = U.buffer(45).buffer(-5).buffer(5)
obst = [g.buffer(2.5) for g, _ in tiles(U, 'roads', ('major_road', 'minor_road'), True)]
obst += [g for g, _ in tiles(U, 'landuse', ('pier',))] + [g for g, _ in tiles(U, 'buildings', ('building',))]
for e in json.load(open('data/osm.json'))['elements']:
    if e['type'] == 'way' and e.get('tags', {}).get('man_made') == 'pier' and e.get('geometry') and len(e['geometry']) > 1:
        p = [to_m(q['lon'], q['lat']) for q in e['geometry']]; obst.append(LineString(p).buffer(1.5))
OBST = unary_union(obst)
areas = [g for g, _ in tiles(U, 'landuse', ('beach', 'park', 'pedestrian'))]
lines = [g.boundary for g in obst + areas]
for lv in (tide['levels'][0], tide['levels'][-1]): lines.append(fix(transform(to_m, shape(lv))).boundary)
hw = d.get('highwater')
if hw: lines.append(transform(to_m, shape(hw)))
cut = unary_union(lines).intersection(REGION.buffer(1))
faces = [f for f in polygonize(unary_union([cut, REGION.boundary])) if f.representative_point().within(REGION)]
ground = []
for f in faces:
    if f.intersection(OBST).area > .6 * f.area: continue
    ground.append(f.difference(OBST) if f.intersects(OBST) else f)
ground = [g for gg in ground for g in (gg.geoms if hasattr(gg, 'geoms') else [gg]) if g.geom_type == 'Polygon' and not g.is_empty]
# tiny or thin faces are merged into the neighbour they share the most edge with, so every bit is tappable
def small(g): return g.area < 40 or g.buffer(-1).is_empty
for _ in range(4):
    keep = [g for g in ground if not small(g)]; tiny = [g for g in ground if small(g)]
    if not tiny: break
    for t in tiny:
        best, bl = None, 0
        for i, k in enumerate(keep):
            l = k.buffer(.6).intersection(t.boundary).length
            if l > bl: best, bl = i, l
        if best is not None: keep[best] = unary_union([keep[best], t.buffer(.3)]).buffer(.05).buffer(-.05)
    ground = [g for gg in keep for g in (gg.geoms if hasattr(gg, 'geoms') else [gg]) if g.geom_type == 'Polygon']
feats = []
for i, g in enumerate(ground):
    ll = transform(to_ll, g.simplify(.4))
    feats.append({'type': 'Feature', 'properties': {'i': i, 'a': round(g.area)}, 'geometry': json.loads(json.dumps(mapping(ll)), parse_float=lambda s: round(float(s), 6))})
json.dump({'type': 'FeatureCollection', 'features': feats}, open('data/zone-pieces.json', 'w'), separators=(',', ':'))
print(len(feats), 'pieces', round(os.path.getsize('data/zone-pieces.json') / 1e6, 2), 'MB')
