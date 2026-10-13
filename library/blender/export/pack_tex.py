"""Texture post-process (system python): ORM packing for the hero books, skin tint for the hand, tidy env atlases.

  python pack_tex.py
Reads work/tex/*.png written by hero_bake / hand_bake / env_bake, writes <name>_orm.png, hand_base_web.png, atlas_<g>_web.png.
"""
import os, sys, json
import numpy as np
from PIL import Image

TEX = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'work', 'tex')
BOOKS = ['Book1_Code', 'Book2_Moving', 'Book3_Untold']


def load(n, mode='RGB'):
    return Image.open(os.path.join(TEX, n)).convert(mode)


for nm in BOOKS:
    p = os.path.join(TEX, nm + '_rough.png')
    if not os.path.exists(p):
        continue
    r = np.asarray(load(nm + '_rough.png'))[..., 0]
    m = np.asarray(load(nm + '_metal.png'))[..., 0]
    orm = np.dstack([np.full_like(r, 255), r, m])
    Image.fromarray(orm).save(os.path.join(TEX, nm + '_orm.png'))
    print('PACK orm', nm, 'rough mean %.2f metal mean %.3f max %d' % (r.mean() / 255, m.mean() / 255, m.max()))

p = os.path.join(TEX, 'hand_base.png')
if os.path.exists(p):
    a = np.asarray(load('hand_base.png'), np.float32) / 255.0
    # Cycles blurs red light under the skin (subsurface 0.2, radius 1 / 0.24 / 0.1): a touch warmer + softer saturation
    a = a * np.array([1.035, 0.985, 0.97], np.float32)
    grey = a.mean(axis=2, keepdims=True)
    a = grey + (a - grey) * 1.04
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(TEX, 'hand_base_web.png'))
    print('PACK hand_base_web')

for g in ('shelf', 'wall', 'fire', 'books'):
    p = os.path.join(TEX, 'atlas_%s.png' % g)
    if os.path.exists(p):
        Image.open(p).convert('RGB').save(os.path.join(TEX, 'atlas_%s_web.png' % g))
