"""Projection bake (system python): pushes the Cycles poster (flames removed) into the env atlases through the UV pass, so every texel
the hero camera sees carries exactly what the real render shows there (fire light, specular sheen, shadows, wood cracks).  Texels the
camera never sees (behind the hero books, inside gaps) keep the low-res diffuse bake, scaled per group by the median projected/diffuse
ratio.  Output: work/tex/atlas_<group>_web.png (display-referred, ready to be the Env_* base colour).

  python composite_atlas.py [--poster work/poster_wide_nofire.png] [--res shelf=4096,wall=2048,fire=1024,books=3072]
"""
import os, sys, argparse
import numpy as np
import cv2
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'work'); TEX = os.path.join(WORK, 'tex')
ap = argparse.ArgumentParser()
ap.add_argument('--poster', default=os.path.join(WORK, 'poster_wide_nofire.png'))
ap.add_argument('--res', default='shelf=4096,wall=2048,fire=1024,books=3072')
ap.add_argument('--pad', type=int, default=8)
ap.add_argument('--groups', default='')
a = ap.parse_args()
res = {k: int(v) for k, v in (kv.split('=') for kv in a.res.split(','))}
if a.groups:
    res = {g: res[g] for g in a.groups.split(',')}

P = cv2.imread(a.poster, cv2.IMREAD_UNCHANGED)
P = (P[..., ::-1].astype(np.float32) / (65535.0 if P.dtype == np.uint16 else 255.0))      # RGB, 0..1 display-referred
H, W = P.shape[:2]


def to_lin(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def to_srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


PL = to_lin(P)
for g, R in res.items():
    uvp = np.load(os.path.join(WORK, 'uvpass_%s.npy' % g))
    assert uvp.shape[:2] == (H, W), (uvp.shape, P.shape)
    m = uvp[..., 2] > 0.5
    u, v = uvp[..., 0], uvp[..., 1]
    # a pixel is trusted when its neighbours are the same surface (no silhouette / seam / occluder edge mixed in by the poster's AA)
    ok = m.copy()
    tol = 2.5 / R
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        nb = np.roll(m, (dy, dx), (0, 1))
        du = np.abs(u - np.roll(u, (dy, dx), (0, 1))); dv = np.abs(v - np.roll(v, (dy, dx), (0, 1)))
        ok &= nb & (du < tol) & (dv < tol)
    tx = np.clip((u[ok] * R).astype(np.int64), 0, R - 1)
    ty = np.clip((v[ok] * R).astype(np.int64), 0, R - 1)
    idx = ty * R + tx
    cnt = np.bincount(idx, minlength=R * R).astype(np.float32)
    acc = np.stack([np.bincount(idx, weights=PL[..., c][ok], minlength=R * R) for c in range(3)], axis=-1).astype(np.float32)
    covered = cnt > 0
    avg = np.zeros((R * R, 3), np.float32)
    avg[covered] = acc[covered] / cnt[covered, None]
    proj = to_srgb(avg).reshape(R, R, 3)                    # row index = v (bottom-up, Blender convention)
    cov = covered.reshape(R, R)
    # close pin-holes (texels larger than a pixel can leave gaps) and pad the islands so mip-maps do not bleed black
    dist, (iy, ix) = ndi.distance_transform_edt(~cov, return_indices=True)
    near = (dist <= a.pad) & ~cov
    proj_f = proj.copy()
    proj_f[near] = proj[iy[near], ix[near]]
    have = cov | near
    # fallback for the rest: the low-res LINEAR diffuse bake, mapped to display values with a curve measured on the covered texels
    # (scene-linear diffuse x per-channel gain -> the display value the poster shows there), so it needs no tone-mapper of its own
    lo = np.load(os.path.join(TEX, 'lo_%s.npy' % g))                     # Blender bottom-up, scene linear
    fb_lin = cv2.resize(lo, (R, R), interpolation=cv2.INTER_LINEAR)
    sel = cov & (fb_lin.sum(axis=2) > 2e-4)
    lum = lambda a_: 0.2126 * a_[..., 0] + 0.7152 * a_[..., 1] + 0.0722 * a_[..., 2]
    xl, yl = np.log10(np.maximum(lum(fb_lin)[sel], 1e-6)), np.log10(np.maximum(lum(proj)[sel], 1e-4))
    keep = (xl > np.percentile(xl, 3)) & (xl < np.percentile(xl, 97))
    b, a0 = np.polyfit(xl[keep], yl[keep], 1)
    b = float(np.clip(b, 0.2, 0.8))
    a0 = float(np.median(yl[keep] - b * xl[keep]))                        # display lum ~ 10^a0 * L^b
    base = (10 ** a0) * np.power(np.maximum(fb_lin, 0), b)
    r = np.array([np.median(proj[..., c][sel] / np.maximum(base[..., c][sel], 1e-4)) for c in range(3)])
    out_fb = np.clip(base * np.clip(r, 0.3, 3.0), 0, 1)
    gain = r
    out = np.where(have[..., None], proj_f, np.clip(out_fb, 0, 1))
    png = (np.clip(out[::-1], 0, 1) * 255 + 0.5).astype(np.uint8)       # back to top-down
    cv2.imwrite(os.path.join(TEX, 'atlas_%s_web.png' % g), png[..., ::-1])
    print('COMPOSITE %-5s R=%d  pixels used %d  texels covered %.1f%% (+pad %.1f%%)  fallback gain %s' % (
        g, R, ok.sum(), 100 * cov.mean(), 100 * (have.mean() - cov.mean()), np.round(gain, 2)))
