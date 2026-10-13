"""V2 photographic grade (post): warm highlights, muted deep shadows, slight desaturation, soft glow, vignette, fine grain.
Works on 8/16-bit PNG from Blender (AgX display-referred).  Usage (sci venv python, has cv2):
   grade_v2.py in.png out.jpg [--seed N]       |   as module: grade(img_float01, w_seed) -> float01
"""
import sys, os
import numpy as np, cv2

P = dict(
    exposure=1.02,        # linear-ish gain before the curve
    gamma=1.00,          # >1 darkens mids
    shadow=0.022,        # lift of the blacks toward warm brown (additive in the shadows only)
    shadow_rgb=(1.00, 0.72, 0.50),
    toe=0.0,
    sat=0.88,
    warm=(1.00, 1.02, 1.10),   # multipliers, applied in display space
    split_hi=(1.02, 0.98, 0.80),
    glow=0.60, glow_thr=0.60, glow_sigma=0.012,    # sigma as a fraction of image width
    vig=0.38,
    grain=0.012,
    soft=0.55,
)


def grade(img, seed=0, p=None):
    p = {**P, **(p or {})}
    h, w = img.shape[:2]
    x = np.clip(img * p['exposure'], 0, 1.5)
    x = np.power(np.clip(x, 0, None), p['gamma'])
    # shadows: warm brown lift that fades out by mid-grey
    lum = (x * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
    sh = np.clip(1 - lum / 0.35, 0, 1) ** 2
    x = x + p['shadow'] * sh * np.array(p['shadow_rgb'], np.float32)
    # saturation
    lum = (x * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
    x = lum + (x - lum) * p['sat']
    # colour balance: warm everywhere, a bit warmer in the highlights
    x = x * np.array(p['warm'], np.float32)
    hi = np.clip((lum - 0.40) / 0.35, 0, 1)
    x = x * (1 + hi * (np.array(p['split_hi'], np.float32) - 1))
    # soft filmic shoulder on the very top so highlights roll off
    xs = np.maximum(x, 0.8)
    x = np.where(x > 0.8, 0.8 + (xs - 0.8) / (1 + 2.2 * (xs - 0.8)), x)
    x = np.clip(x, 0, 1)
    # glow (halation) from the bright parts
    if p['glow'] > 0:
        l2 = x.max(-1, keepdims=True)
        m = np.clip((l2 - p['glow_thr']) / (1 - p['glow_thr']), 0, 1) * x
        sig = max(1.0, p['glow_sigma'] * w)
        g = cv2.GaussianBlur(m, (0, 0), sig) * 0.65 + cv2.GaussianBlur(m, (0, 0), sig * 3.0) * 0.35
        g = g * np.array([1.0, 0.82, 0.55], np.float32)
        x = 1 - (1 - x) * (1 - np.clip(g * p['glow'], 0, 1))
    # vignette
    if p['vig'] > 0:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        r2 = ((xx - w * 0.42) / (w * 0.72)) ** 2 + ((yy - h * 0.5) / (h * 0.70)) ** 2
        x = x * (1 - p['vig'] * np.clip(r2 - 0.12, 0, None))[..., None]
    if p['soft'] > 0:
        x = cv2.GaussianBlur(x, (0, 0), p['soft'] * w / 1920.0)
    if p['grain'] > 0:
        rng = np.random.default_rng(seed)
        n = rng.normal(0, p['grain'], (h, w, 1)).astype(np.float32)
        n = cv2.GaussianBlur(n, (0, 0), 0.7 * w / 1920.0)[..., None] if n.ndim == 3 and False else n
        lum = (x * np.array([0.2126, 0.7152, 0.0722], np.float32)).sum(-1, keepdims=True)
        x = x + n * (0.5 + 0.8 * np.sqrt(np.clip(lum, 0, 1)))
    return np.clip(x, 0, 1)


def load(path):
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im.ndim == 3 and im.shape[2] == 4:
        im = im[..., :3]
    im = im[..., ::-1].astype(np.float32)
    return im / (65535.0 if im.max() > 255 else 255.0)


def save_jpg(x, path, q=93):
    cv2.imwrite(path, (np.clip(x, 0, 1)[..., ::-1] * 255 + 0.5).astype(np.uint8), [cv2.IMWRITE_JPEG_QUALITY, q])


if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    over = {}
    for a in sys.argv[3:]:
        if '=' in a:
            k, v = a.split('=', 1)
            over[k] = eval(v)
    save_jpg(grade(load(src), 1, over), dst)
    print('graded ->', dst)
