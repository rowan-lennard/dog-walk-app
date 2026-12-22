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
def tiles(area, layer, kinds, line=False):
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
                g = ft['geometry']; nm = ft['properties'].get('name') or ft['properties'].get('kind')
                try:
                    if line:
                        ls = [g['coordinates']] if g['type'] == 'LineString' else g['coordinates'] if g['type'] == 'MultiLineString' else []
                        out += [(LineString([pt(c) for c in l]), nm) for l in ls]
                    else:
                        ps = g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']] if g['type'] == 'Polygon' else []
                        out += [(Polygon([pt(c) for c in p[0]], [[pt(c) for c in h] for h in p[1:]]).buffer(0), nm) for p in ps]
                except Exception: pass
    return out
