"""Renders the baked env atlases shadeless (emission = the lit atlas) from the hero camera, next to nothing else, to compare with the
real Cycles poster.  Atlases are display-referred already, so the view transform is Standard.

  blender -b work/env_final.blend -P validate_env.py -- --out work/val_env.png [--res 1600x900] [--with-books]
"""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--out', default=os.path.join(WORK, 'val_env.png'))
ap.add_argument('--res', default='1600x900')
ap.add_argument('--samples', type=int, default=8)
ap.add_argument('--raw', action='store_true')
a = ap.parse_args(argv)
sc = bpy.context.scene
drop_fire_sim()
cam = set_hero_cam(sc)
for ob in bpy.data.objects:
    if ob.type == 'MESH' and not ob.name.startswith('Env_'):
        ob.hide_render = True
    if ob.type == 'LIGHT':
        ob.hide_render = True
for ob in bpy.data.objects:
    if ob.name.startswith('Env_'):
        m = ob.data.materials[0]
        nt = m.node_tree
        tex = [n for n in nt.nodes if n.type == 'TEX_IMAGE'][0]
        out = [n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'][0]
        em = nt.nodes.new('ShaderNodeEmission')
        nt.links.new(tex.outputs['Color'], em.inputs['Color'])
        nt.links.new(em.outputs[0], out.inputs['Surface'])
sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.0
vs = sc.view_settings
vs.view_transform = 'Standard'; vs.look = 'None'; vs.exposure = 0.0
r = sc.render
r.engine = 'CYCLES'
cy = sc.cycles
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'; prefs.refresh_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')
cy.device = 'GPU'; cy.samples = a.samples; cy.use_denoising = False
r.resolution_x, r.resolution_y = (int(v) for v in a.res.split('x'))
if a.raw:
    vs.view_transform = 'Raw'; r.image_settings.file_format = 'OPEN_EXR'; r.image_settings.color_depth = '32'; r.image_settings.color_mode = 'RGB'
else:
    r.image_settings.file_format = 'PNG'; r.image_settings.color_depth = '8'
r.filepath = a.out
bpy.ops.render.render(write_still=True)
print('VALENV rendered', a.out)
