# Makes data/lidar.npz (heights above Ordnance Datum Newlyn, cm, 5 m cells) from the Environment
# Agency's LIDAR Composite DTM tiles (2 m, 2022, open government licence). The service's
# download API refuses our requests, so Rowan downloaded the tiles by hand into a shared Drive
# folder; the "Fetch beach heights" workflow copies them here, runs this, and keeps only the result.
# Usage: python3 tools/fetch_lidar.py <folder with the unzipped tiles>
import sys, glob, os, re
import numpy as np, tifffile
from scipy.ndimage import uniform_filter

src = sys.argv[1]
R = 5
tiles = []
for f in sorted(glob.glob(os.path.join(src, '**', '*'), recursive=True)):
    ext = f.lower().rsplit('.', 1)[-1]
    if ext in ('tif', 'tiff'):
        t = tifffile.TiffFile(f); a = t.asarray().astype('float32')
        tg = t.pages[0].tags
        if 34264 in tg: mt = tg[34264].value; sx, x0, sy, y1 = mt[0], mt[3], -mt[5], mt[7]
        else:
            sc = tg[33550].value; tp = tg[33922].value; sx, sy, x0, y1 = sc[0], sc[1], tp[3], tp[4]
        nod = tg[42113].value if 42113 in tg else None
        if nod is not None: a[a == float(nod)] = np.nan
    elif ext == 'asc':
        with open(f) as fh: h = {k.lower(): float(v) for k, v in (fh.readline().split() for _ in range(6))}
        a = np.loadtxt(f, skiprows=6, dtype='float32'); a[a == h['nodata_value']] = np.nan
        sx = sy = h['cellsize']; x0 = h['xllcorner']; y1 = h['yllcorner'] + a.shape[0] * sy
    else: continue
    a[(a < -100) | (a > 1000)] = np.nan
    print(os.path.relpath(f, src), a.shape, 'cell', sx, 'corner', x0, y1, 'with data', round(float(np.isfinite(a).mean()), 2))
    tiles.append((a, sx, sy, x0, y1))
if not tiles: raise SystemExit('no tiles found in ' + src)
X0 = int(min(t[3] for t in tiles) // R * R); X1 = int(max(t[3] + t[0].shape[1] * t[1] for t in tiles) // R * R + R)
Y1 = int(max(t[4] for t in tiles) // R * R + R); Y0 = int(min(t[4] - t[0].shape[0] * t[2] for t in tiles) // R * R)
out = np.full(((Y1 - Y0) // R, (X1 - X0) // R), np.nan, dtype='float32')
for a, sx, sy, x0, y1 in tiles:
    # 2 m to 5 m: mean of the 3x3 block (6 m) around each 5 m cell centre, where at least a third has data
    ok = np.isfinite(a).astype('float32')
    s, c = uniform_filter(np.nan_to_num(a), 3), uniform_filter(ok, 3)
    m = np.where(c > .3, s / np.maximum(c, 1e-6), np.nan)
    # 5 m cell centres that fall in this tile
    cx0 = int(np.ceil((x0 - X0) / R)); cx1 = int(np.floor((x0 + a.shape[1] * sx - X0) / R))
    cy0 = int(np.ceil((Y1 - y1) / R)); cy1 = int(np.floor((Y1 - (y1 - a.shape[0] * sy)) / R))
    cols = np.arange(cx0, cx1); rows = np.arange(cy0, cy1)
    ci = np.clip(((X0 + (cols + .5) * R - x0) / sx).astype(int), 0, a.shape[1] - 1)
    ri = np.clip(((y1 - (Y1 - (rows + .5) * R)) / sy).astype(int), 0, a.shape[0] - 1)
    part = m[np.ix_(ri, ci)]
    dst = out[cy0:cy1, cx0:cx1]
    out[cy0:cy1, cx0:cx1] = np.where(np.isfinite(part), part, dst)
z = np.where(np.isfinite(out), np.round(out * 100), -32768).astype('int16')  # centimetres above ODN
np.savez_compressed('data/lidar.npz', z=z, x0=X0, y1=Y1, res=R)
print('saved', z.shape, 'with data', round(float((z > -32768).mean()), 3), 'range m', float(np.nanmin(out)), float(np.nanmax(out)))
