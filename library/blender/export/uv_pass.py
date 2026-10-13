"""UV pass for the projection bake: for every env group renders the hero view with Env_<group> emitting (u, v, 1) and everything else
black (they still occlude), 1 sample, no pixel filter -> work/uvpass_<group>.npy  (H, W, 3) float32, top row first, same pixel grid as
the poster render.  composite_atlas.py then pushes the poster pixels into the atlas texels these pixels map to.

  blender -b work/env_final.blend -P uv_pass.py -- [--res 2400x1350]
"""
import sys, os, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--res', default='2400x1350')
a = ap.parse_args(argv)
sc = bpy.context.scene
drop_fire_sim()
cam = set_hero_cam(sc)
for n in ['HandRig'] + HAND_PARTS:
    ob = bpy.data.objects.get(n)
    if ob:
        ob.hide_render = True; ob.hide_viewport = True
for ob in bpy.data.objects:
    if ob.type == 'LIGHT':
        ob.hide_render = True
sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.0
r = sc.render
r.engine = 'CYCLES'
cy = sc.cycles
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'; prefs.refresh_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')
cy.device = 'GPU'; cy.samples = 1; cy.use_adaptive_sampling = False; cy.use_denoising = False
try:
    cy.pixel_filter_type = 'BOX'; cy.filter_width = 0.01
except Exception as e:
    print('UVPASS filter props', e)
r.resolution_x, r.resolution_y = (int(v) for v in a.res.split('x'))
r.resolution_percentage = 100
vs = sc.view_settings
vs.view_transform = 'Raw'; vs.look = 'None'; vs.exposure = 0.0
r.image_settings.file_format = 'OPEN_EXR'; r.image_settings.color_depth = '32'; r.image_settings.color_mode = 'RGB'


def mat_black():
    m = bpy.data.materials.new('uvpass_black'); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0, 0, 0, 1)
    nt.links.new(em.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m


def mat_uv():
    m = bpy.data.materials.new('uvpass_uv'); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    uv = nt.nodes.new('ShaderNodeUVMap'); uv.uv_map = 'UVMap'
    add = nt.nodes.new('ShaderNodeVectorMath'); add.operation = 'ADD'; add.inputs[1].default_value = (0, 0, 1)
    nt.links.new(uv.outputs['UV'], add.inputs[0])
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(add.outputs['Vector'], em.inputs['Color'])
    nt.links.new(em.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m


black, uvm = mat_black(), mat_uv()
for ob in bpy.data.objects:
    if ob.type != 'MESH':
        continue
    for p in ob.data.polygons:
        p.material_index = 0
    ob.data.materials.clear()
    ob.data.materials.append(black)
envs = {'shelf': 'Env_Shelf', 'wall': 'Env_Wall', 'fire': 'Env_Fire', 'books': 'Env_Books'}
for g, nm in envs.items():
    ob = bpy.data.objects.get(nm)
    if ob is None:
        continue
    ob.data.materials.clear(); ob.data.materials.append(uvm)
    r.filepath = os.path.join(WORK, 'uvpass_%s.exr' % g)
    bpy.ops.render.render(write_still=True)
    ob.data.materials.clear(); ob.data.materials.append(black)
    im = bpy.data.images.load(r.filepath, check_existing=False)
    arr = np.array(im.pixels[:], dtype=np.float32).reshape(im.size[1], im.size[0], 4)[::-1, :, :3]
    np.save(os.path.join(WORK, 'uvpass_%s.npy' % g), arr)
    print('UVPASS', g, arr.shape, 'covered px', int((arr[..., 2] > 0.5).sum()))
    bpy.data.images.remove(im)
