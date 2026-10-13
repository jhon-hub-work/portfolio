"""Env step 3: bake world transforms into the low-poly env copies, give each group one 'lit atlas' material and join them
into Env_Shelf / Env_Wall / Env_Fire / Env_Books.  Run on work/env_baked.blend with the atlas PNGs (optionally cleaned).

  blender -b work/env_baked.blend -P env_final.py -- [--tex work/tex] [--out work/env_final.blend] [--suffix ""]
"""
import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--tex', default=TEX)
ap.add_argument('--suffix', default='')
ap.add_argument('--ext', default='png')
ap.add_argument('--out', default=os.path.join(WORK, 'env_final.blend'))
a = ap.parse_args(argv)

NAMES = {'shelf': 'Env_Shelf', 'wall': 'Env_Wall', 'fire': 'Env_Fire', 'books': 'Env_Books'}
sc = bpy.context.scene


def lit_material(name, path, rough=0.92):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type not in ('OUTPUT_MATERIAL', 'BSDF_PRINCIPLED'):
            nt.nodes.remove(n)
    p = nt.nodes['Principled BSDF']
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = 'sRGB' if path.endswith('.png') else 'Linear Rec.709'
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = img; t.interpolation = 'Linear'
    nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = 0.0
    p.inputs['Specular IOR Level'].default_value = 0.15
    return m


for g, name in NAMES.items():
    objs = [o for o in bpy.data.objects if o.get('env_group') == g]
    if not objs or not os.path.exists(os.path.join(a.tex, 'atlas_%s%s.%s' % (g, a.suffix, a.ext))):
        print('ENVFINAL skip', g)
        continue
    for o in objs:
        me = o.data
        me.transform(o.matrix_world)
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
        me.materials.clear()
        for p in me.polygons:
            p.material_index = 0
    sel_many(objs, active=objs[0])
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name; ob.data.name = name
    ob.data.materials.append(lit_material('lit_' + g, os.path.join(a.tex, 'atlas_%s%s.%s' % (g, a.suffix, a.ext))))
    for k in list(ob.keys()):
        del ob[k]
    ob.modifiers.clear()
    print('ENVFINAL', name, 'tris', sum(len(p.vertices) - 2 for p in ob.data.polygons), 'uv', [u.name for u in ob.data.uv_layers])
bpy.ops.wm.save_as_mainfile(filepath=a.out)
