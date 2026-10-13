"""poster.webp (1600 px wide, <= 180 KB), poster_mobile.webp (portrait, 900 px wide) and hotspots.json from the Cycles renders in work/."""
import os, io, json, sys
import numpy as np
import cv2
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'work')
OUT = r'D:\Work\Claude\portfolio\assets\library'
LIMIT = 178 * 1024


def load8(path, w):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    im8 = (im / 257.0).round().astype(np.uint8) if im.dtype == np.uint16 else im
    h = int(round(im8.shape[0] * w / im8.shape[1]))
    return Image.fromarray(cv2.resize(im8, (w, h), interpolation=cv2.INTER_AREA)[..., ::-1])


def save_under(im, path, limit=LIMIT):
    lo, hi, best = 40, 98, None
    while lo <= hi:
        q = (lo + hi) // 2
        b = io.BytesIO(); im.save(b, 'WEBP', quality=q, method=6)
        if len(b.getvalue()) <= limit:
            best = (q, b.getvalue()); lo = q + 1
        else:
            hi = q - 1
    open(path, 'wb').write(best[1])
    return best[0], len(best[1])


res = {}
for mode, src, w, name in (('wide', 'poster_wide.png', 1600, 'poster.webp'), ('portrait', 'poster_portrait.png', 900, 'poster_mobile.webp')):
    p = os.path.join(WORK, src)
    if not os.path.exists(p):
        print('POSTERS missing', src); continue
    im = load8(p, w)
    q, n = save_under(im, os.path.join(OUT, name))
    print('POSTERS %s %dx%d q%d %d KB' % (name, im.size[0], im.size[1], q, n // 1024))
    hs = json.load(open(os.path.join(WORK, 'hotspots_%s.json' % mode)))
    vis = json.load(open(os.path.join(WORK, 'hotspots_vis_%s.json' % mode)))['boxes']
    hs['boxes'] = {k: {kk: vv for kk, vv in v.items() if kk != 'visible_px'} for k, v in vis.items()}
    res[name] = dict(file=name, width=im.size[0], height=im.size[1], boxes=hs['boxes'], frame=hs['frame'],
                     camera=hs['camera'] if mode == 'portrait' else None)
out = dict(note='boxes are normalised 0..1 of the image (origin top-left, y down) around each book at rest; node names are the glTF nodes',
           books={'Book1_Code': 'blue / CODE & AUTOMATION / middle', 'Book2_Moving': 'green / MOVING PICTURES / right',
                  'Book3_Untold': 'red / UNTOLD CHAPTERS / leaning left'}, images=res)
if res.get('poster_mobile.webp'):
    out['images']['poster_mobile.webp'].pop('camera', None)
json.dump(out, open(os.path.join(OUT, 'hotspots.json'), 'w'), indent=1)
print('POSTERS hotspots.json written')
