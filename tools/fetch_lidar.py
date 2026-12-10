# Fetches the Environment Agency's LIDAR Composite DTM (2 m, 2022) for the foreshore
# around our stretches and saves it at 5 m as data/lidar.npz. Run by the "Fetch beach
# heights" workflow: the cloud sandbox can't reach environment.data.gov.uk, but GitHub can.
# Heights are metres above Ordnance Datum Newlyn (ODN). Open Government Licence v3.0.
import json, re, io, time, urllib.request, urllib.error, urllib.parse
import numpy as np, tifffile
from scipy.ndimage import uniform_filter
from shapely.geometry import shape, box
from shapely.ops import unary_union, transform
from pyproj import Transformer

BASE = 'https://environment.data.gov.uk/spatialdata/'
NAMES = ['lidar-composite-digital-terrain-model-dtm-2m', 'lidar-composite-digital-terrain-model-dtm-2m-2022']
UA = {'User-Agent': 'dog-walk-app (github.com/rowan-lennard/dog-walk-app)'}
def get(url, tries=6):
    # the service answers 429 when asked too often, so wait (as long as it says) and try again
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                return r.read(), r.headers.get('Content-Type', '')
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get('Retry-After') or 0) or 30 * (i + 1)
            print('retry', i, e, 'waiting', wait, url[-120:]); time.sleep(wait)
        except Exception as e:
            print('retry', i, e, url[-120:]); time.sleep(20)
    raise SystemExit('failed: ' + url)

for n in NAMES:
    WCS = BASE + n + '/wcs'
    try:
        with urllib.request.urlopen(urllib.request.Request(WCS + '?service=WCS&version=2.0.1&request=GetCapabilities', headers=UA), timeout=120) as r:
            cap = r.read().decode('utf8', 'replace'); break
    except Exception as e: print('no WCS at', WCS, e)
else: raise SystemExit('no WCS found')
print('using', WCS)
ids = re.findall(r'CoverageId>([^<]+)</', cap)
print('coverages', ids)
cid = ids[0]
desc = get(WCS + '?service=WCS&version=2.0.1&request=DescribeCoverage&coverageId=' + urllib.parse.quote(cid))[0].decode('utf8', 'replace')
print(desc[:2500])
axes = re.search(r'axisLabels="([^"]+)"', desc).group(1).split()
print('axes', axes)

# The area: 1.8 km around each stretch, in British National Grid, in tiles
to_m = Transformer.from_crs(4326, 27700, always_xy=True).transform
Z = json.load(open('data/zones.json'))['zones']
area = unary_union([transform(to_m, shape(z['geom'])).buffer(1800) for z in Z.values()])
x0, y0, x1, y1 = [int(v // 100 * 100) for v in area.bounds]
x1 += 100; y1 += 100
R, T = 5, 1500  # 1.5 km tiles (750 x 750 cells): bigger requests were refused
out = np.full(((y1 - y0) // R, (x1 - x0) // R), np.nan, dtype='float32')
for tx in range(x0, x1, T):
    for ty in range(y0, y1, T):
        ex, ny_ = min(tx + T, x1), min(ty + T, y1)
        if not box(tx, ty, ex, ny_).intersects(area): continue
        q = [('service', 'WCS'), ('version', '2.0.1'), ('request', 'GetCoverage'), ('coverageId', cid), ('format', 'image/tiff'),
             ('subset', f'{axes[0]}({tx},{ex})'), ('subset', f'{axes[1]}({ty},{ny_})')]
        time.sleep(2)
        data, ct = get(WCS + '?' + urllib.parse.urlencode(q))
        if data[:4] not in (b'II*\x00', b'MM\x00*'):
            print('not a tiff', tx, ty, ct, data[:400]); continue
        a = tifffile.imread(io.BytesIO(data)).astype('float32')
        if a.ndim == 3: a = a[..., 0] if a.shape[-1] < 5 else a[0]
        a[(a < -100) | (a > 1000)] = np.nan
        w, h = ex - tx, ny_ - ty
        print('tile', tx, ty, a.shape, 'expect', (h // 2, w // 2), 'with data', round(float(np.isfinite(a).mean()), 2))
        if abs(a.shape[0] - h // 2) > 1 or abs(a.shape[1] - w // 2) > 1: continue
        # 2 m to 5 m: mean of the 3x3 block (6 m) around each 5 m cell centre, where at least a third has data
        ok = np.isfinite(a).astype('float32')
        s, c = uniform_filter(np.nan_to_num(a), 3), uniform_filter(ok, 3)
        m = np.where(c > .3, s / np.maximum(c, 1e-6), np.nan)
        rows = np.minimum(((np.arange(h // R) + .5) * R / 2).astype(int), a.shape[0] - 1)
        cols = np.minimum(((np.arange(w // R) + .5) * R / 2).astype(int), a.shape[1] - 1)
        part = m[np.ix_(rows, cols)]
        r0, c0 = (y1 - ny_) // R, (tx - x0) // R  # rows run north to south
        out[r0:r0 + part.shape[0], c0:c0 + part.shape[1]] = part
z = np.where(np.isfinite(out), np.round(out * 100), -32768).astype('int16')  # centimetres above ODN
np.savez_compressed('data/lidar.npz', z=z, x0=x0, y1=y1, res=R)
print('saved', z.shape, 'with data', round(float((z > -32768).mean()), 3))
