"""Re-save the linear env atlases (EXR from env_bake.py) as display-referred PNGs with the scene's Filmic look plus an exposure offset per
group (the diffuse-only bake misses the specular sheen of the real render, so it is a bit darker; the offset makes the baked env match
the Cycles poster on average).

  blender -b work/env_prep.blend -P env_retone.py -- --ev shelf=0.5,wall=0.7,fire=0.1,books=0.5 [--src ""] [--dst _web]
"""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--ev', default='shelf=0.5,wall=0.7,fire=0.1,books=0.5')
ap.add_argument('--src', default='')
ap.add_argument('--dst', default='_web')
a = ap.parse_args(argv)
sc = bpy.context.scene
base_ev = sc.view_settings.exposure
for kv in a.ev.split(','):
    g, ev = kv.split('=')
    p = os.path.join(TEX, 'atlas_%s%s.exr' % (g, a.src))
    if not os.path.exists(p):
        print('RETONE missing', p); continue
    im = bpy.data.images.load(p)
    im.colorspace_settings.name = 'Linear Rec.709'
    sc.view_settings.exposure = base_ev + float(ev)
    out = os.path.join(TEX, 'atlas_%s%s.png' % (g, a.dst))
    save_image(im, out, scene=sc)
    print('RETONE %s +%.2f EV -> %s' % (g, float(ev), out))
    bpy.data.images.remove(im)
