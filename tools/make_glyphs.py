"""Make MapLibre glyph files (SDF .pbf) for Fraunces, the Seaside style's label font.

    python3 tools/make_glyphs.py

Reads the variable Fraunces fonts in tools/fonts (SIL Open Font License),
fixes the axes to the Seaside settings (SOFT 100, WONK 1), and writes
fonts/<stack>/<range>.pbf for the Latin ranges UK place names need.
Needs: pip install fonttools brotli freetype-py numpy scipy
"""
import io, os
import numpy as np
import freetype
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from scipy.ndimage import distance_transform_edt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'fonts')
SIZE, BUFFER, RADIUS, CUTOFF, SCALE = 24, 3, 8, 0.25, 4   # what MapLibre expects; SCALE = supersampling
TOP_OFFSET = 25   # glyph top is stored relative to this, matching the Noto Sans files
RANGES = [(0, 255), (256, 511), (512, 767), (7680, 7935), (8192, 8447)]
STACKS = {  # stack name: (style, axis settings). opsz is low because labels are small.
    'Fraunces Regular': ('normal', {'wght': 500, 'opsz': 14}),
    'Fraunces SemiBold': ('normal', {'wght': 640, 'opsz': 14}),
    'Fraunces Italic': ('italic', {'wght': 480, 'opsz': 14}),
}

def faces(style, axes):
    out = []
    for subset in ('latin', 'latin-ext'):
        f = TTFont(os.path.join(HERE, 'fonts', f'fraunces-{subset}-full-{style}.woff2'))
        f = instancer.instantiateVariableFont(f, {**axes, 'SOFT': 100, 'WONK': 1})
        f.flavor = None
        buf = io.BytesIO(); f.save(buf)
        face = freetype.Face(io.BytesIO(buf.getvalue()))
        face.set_pixel_sizes(0, SIZE * SCALE)
        out.append(face)
    return out

def sdf(face, cp):
    face.load_char(cp, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_TARGET_NORMAL)
    g = face.glyph; bm = g.bitmap
    adv = round(g.advance.x / 64 / SCALE)
    w, h = bm.width, bm.rows
    if w == 0 or h == 0:
        return dict(w=0, h=0, left=0, top=-TOP_OFFSET, adv=adv, bitmap=b'')
    a = np.array(bm.buffer, dtype=np.uint8).reshape(h, bm.pitch)[:, :w] > 127
    # glyph box in output pixels, padded by BUFFER
    left_hi, top_hi = g.bitmap_left, g.bitmap_top
    x0 = int(np.floor(left_hi / SCALE)); x1 = int(np.ceil((left_hi + w) / SCALE))
    y0 = int(np.floor((top_hi - h) / SCALE)); y1 = int(np.ceil(top_hi / SCALE))   # baseline-up coords
    ow, oh = x1 - x0, y1 - y0
    pad = BUFFER * SCALE
    W, H = (ow + 2 * BUFFER) * SCALE, (oh + 2 * BUFFER) * SCALE
    big = np.zeros((H, W), bool)
    ox = left_hi - x0 * SCALE + pad; oy = (y1 * SCALE - top_hi) + pad
    big[oy:oy + h, ox:ox + w] = a
    outside = distance_transform_edt(~big); inside = distance_transform_edt(big)
    dist = (outside - inside) / SCALE   # signed, in output pixels, positive outside
    c = SCALE // 2
    d = dist[c::SCALE, c::SCALE][:oh + 2 * BUFFER, :ow + 2 * BUFFER]
    v = np.clip(255 - 255 * (d / RADIUS + CUTOFF), 0, 255).round().astype(np.uint8)
    return dict(w=ow, h=oh, left=x0, top=y1 - TOP_OFFSET, adv=adv, bitmap=v.tobytes())

def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7f; n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n: return bytes(out)
def field(num, wire, val):
    key = varint(num << 3 | wire)
    if wire == 0: return key + varint(val)
    return key + varint(len(val)) + val
zz = lambda n: (n << 1) ^ (n >> 31)

def has(face, cp): return face.get_char_index(cp) != 0

for name, (style, axes) in STACKS.items():
    fs = faces(style, axes)
    os.makedirs(os.path.join(OUT, name), exist_ok=True)
    for lo, hi in RANGES:
        body = field(1, 2, name.encode()) + field(2, 2, f'{lo}-{hi}'.encode())
        n = 0
        for cp in range(lo, hi + 1):
            face = next((f for f in fs if has(f, cp)), None)
            if face is None: continue
            g = sdf(face, cp)
            gb = field(1, 0, cp) + (field(2, 2, g['bitmap']) if g['bitmap'] else b'') + field(3, 0, g['w']) + field(4, 0, g['h']) \
                + field(5, 0, zz(g['left'])) + field(6, 0, zz(g['top'])) + field(7, 0, g['adv'])
            body += field(3, 2, gb); n += 1
        with open(os.path.join(OUT, name, f'{lo}-{hi}.pbf'), 'wb') as fh:
            fh.write(field(1, 2, body))
        print(name, f'{lo}-{hi}', n, 'glyphs')
