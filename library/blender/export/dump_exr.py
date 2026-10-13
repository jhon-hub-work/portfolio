"""Dumps the low-res linear diffuse atlases (work/tex/atlas_<g>_lo.exr) to .npy for composite_atlas.py.
  blender -b work/env_prep.blend -P dump_exr.py"""
import bpy, numpy as np, os
W = 'D:/Work/Claude/portfolio/library/blender/export/work/'
for g in ('shelf','wall','fire','books'):
    p = W + 'tex/atlas_%s_lo.exr' % g
    im = bpy.data.images.load(p)
    a = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4)[..., :3]
    np.save(W + 'tex/lo_%s.npy' % g, a)
    print('DUMP', g, a.shape, a.mean())
