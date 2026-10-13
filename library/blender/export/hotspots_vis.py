"""Visible hotspot boxes: renders each hero book white-on-black (everything else black but still occluding) from the poster cameras and
takes the bounding box of the lit pixels -> work/hotspots_vis_<mode>.json (normalised 0..1, y down).
  blender -b work/green.blend -P hotspots_vis.py
"""
import sys, os, json, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *
import numpy as np

sc = bpy.context.scene
sc.frame_set(94)
drop_fire_sim()
for n in ['HandRig'] + HAND_PARTS:
    ob = bpy.data.objects.get(n)
    if ob:
        ob.hide_render = True; ob.hide_viewport = True
for ob in bpy.data.objects:
    if ob.type == 'LIGHT':
        ob.hide_render = True
sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.0
r = sc.render; r.engine = 'CYCLES'; cy = sc.cycles
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'; prefs.refresh_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')
cy.device = 'GPU'; cy.samples = 4; cy.use_adaptive_sampling = False; cy.use_denoising = False
vs = sc.view_settings; vs.view_transform = 'Raw'; vs.look = 'None'; vs.exposure = 0.0
r.image_settings.file_format = 'OPEN_EXR'; r.image_settings.color_depth = '32'; r.image_settings.color_mode = 'RGB'


def mat(col):
    m = bpy.data.materials.new('vis'); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = col
    nt.links.new(em.outputs[0], nt.nodes['Material Output'].inputs['Surface'])
    return m


black, white = mat((0, 0, 0, 1)), mat((1, 1, 1, 1))
for ob in bpy.data.objects:
    if ob.type == 'MESH':
        for p in ob.data.polygons:
            p.material_index = 0
        ob.data.materials.clear(); ob.data.materials.append(black)

for mode in ('wide', 'portrait'):
    cam = set_hero_cam(sc, wide=True)
    cd = cam.data
    if mode == 'portrait':
        set_portrait_cam(cam)
        res = (900, 1600)
    else:
        res = (1600, 900)
    r.resolution_x, r.resolution_y = res
    boxes = {}
    for n in BOOKS:
        objs = [bpy.data.objects[n], bpy.data.objects[n + '_pages']]
        for o in objs:
            o.data.materials.clear(); o.data.materials.append(white)
        r.filepath = os.path.join(WORK, 'vis_tmp.exr')
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(r.filepath, check_existing=False)
        a = np.array(im.pixels[:], dtype=np.float32).reshape(res[1], res[0], 4)[::-1, :, 0]
        bpy.data.images.remove(im)
        ys, xs = np.where(a > 0.5)
        boxes[n] = dict(x0=round(float(xs.min()) / res[0], 4), y0=round(float(ys.min()) / res[1], 4),
                        x1=round(float(xs.max() + 1) / res[0], 4), y1=round(float(ys.max() + 1) / res[1], 4), visible_px=int(len(xs)))
        for o in objs:
            o.data.materials.clear(); o.data.materials.append(black)
        print('HOTVIS', mode, n, boxes[n])
    json.dump(dict(mode=mode, size=list(res), boxes=boxes), open(os.path.join(WORK, 'hotspots_vis_%s.json' % mode), 'w'))
