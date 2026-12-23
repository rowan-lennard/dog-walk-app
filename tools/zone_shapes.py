"""Shared helpers for the zone tools: projection, and the shapes the base map draws (read from data/somerset.pmtiles, zoom 15)."""
import json, math, gzip
import shapely
from shapely.geometry import Polygon, LineString
from shapely.ops import transform
from pyproj import Transformer
from pmtiles.reader import Reader, MmapSource
import mapbox_vector_tile as mvt
to_m = Transformer.from_crs(4326, 27700, always_xy=True).transform
to_ll = Transformer.from_crs(27700, 4326, always_xy=True).transform
fix = lambda g: shapely.make_valid(g).buffer(0)
ZM = 15; n = 2 ** ZM
r = Reader(MmapSource(open('data/somerset.pmtiles', 'rb')))
tx = lambda lon: int((lon + 180) / 360 * n); ty = lambda lat: int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
def tiles(area, layer, kinds, line=False, details=None, props=False):
    """Features of one tile layer inside `area` (a shape in EPSG:27700): list of (shape, name)."""
    lo_, la_, hi_, ha_ = transform(to_ll, area.buffer(80)).bounds
    out = []
    for x in range(tx(lo_), tx(hi_) + 1):
        for y in range(ty(ha_), ty(la_) + 1):
            t = r.get(ZM, x, y)
            if not t: continue
            t = gzip.decompress(t) if t[:2] == b'\x1f\x8b' else t
            lay = mvt.decode(t).get(layer)
            if not lay: continue
            ex = lay.get('extent', 4096)
            def pt(c):
                lon = (x + c[0] / ex) / n * 360 - 180
                lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + 1 - c[1] / ex) / n))))
                return to_m(lon, lat)
            for ft in lay['features']:
                if kinds and ft['properties'].get('kind') not in kinds: continue
                if details and ft['properties'].get('kind_detail') not in details: continue
                g = ft['geometry']; nm = ft['properties'] if props else (ft['properties'].get('name') or ft['properties'].get('kind'))
                try:
                    if line:
                        ls = [g['coordinates']] if g['type'] == 'LineString' else g['coordinates'] if g['type'] == 'MultiLineString' else []
                        out += [(LineString([pt(c) for c in l]), nm) for l in ls]
                    else:
                        ps = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']] if g['type'] == 'Polygon' else []
                        out += [(Polygon([pt(c) for c in p[0]], [[pt(c) for c in h] for h in p[1:]]).buffer(0), nm) for p in ps]
                except Exception: pass
    return out

# ---- how wide the map draws things (index.html road layers; MapLibre line widths are in screen pixels, so the width in
# metres depends on the zoom. Zones follow the drawing at zoom 17, the zoom you work at when fixing an edge.)
REF_ZOOM = 17.0
def _interp(z, stops, base=1.6):
    for (z0, w0), (z1, w1) in zip(stops, stops[1:]):
        if z0 <= z <= z1: t = (base ** (z - z0) - 1) / (base ** (z1 - z0) - 1); return w0 + (w1 - w0) * t
    return stops[-1][1]
def metres_per_px(lat=51.35, z=REF_ZOOM): return 78271.517 * math.cos(math.radians(lat)) / 2 ** z
# half width of the drawn road, including its thin outline (the outline is .9 px wide beside the road)
def road_half_width(kind, z=REF_ZOOM):
    px = _interp(z, [(6, 0), (12, 1.6), (15, 3), (18, 13)]) if kind == 'major_road' else _interp(z, [(13, .6), (15, 2), (18, 9)])
    return (px / 2 + .9) * metres_per_px(z=z)
CUT_ROADS = ('primary', 'secondary', 'tertiary', 'residential', 'unclassified', 'trunk', 'living_street')
from shapely.ops import unary_union
def cut_road_lines(area):
    """The roads zones are kept off (same OSM road types as before), as lines, with their map kind."""
    return tiles(area, 'roads', ('major_road', 'minor_road', 'other'), True, details=CUT_ROADS, props=True)
def drawn_roads(area):
    """The roads as the map draws them at the reference zoom (width of the line plus its outline)."""
    return unary_union([ln.buffer(road_half_width(pr.get('kind'))) for ln, pr in cut_road_lines(area)])
def drawn_piers(area):
    """Piers as drawn: the pier outlines plus the pier line the map draws on top (roads layer, kind_detail pier)."""
    w = _interp(REF_ZOOM, [(12, 0), (12.5, .5), (20, 16)]) / 2 * metres_per_px()
    return unary_union([g for g, _ in tiles(area, 'landuse', ('pier',))] + [ln.buffer(w) for ln, _ in tiles(area, 'roads', None, True, details=('pier',))])
