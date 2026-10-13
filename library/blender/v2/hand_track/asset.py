"""blender -b -P asset.py : build the hand+sleeve asset, export hand_track/model.npz, save hand_track/asset.blend, render a rest-pose test."""
import sys, os
HERE = os.path.dirname(os.path.abspath(__file__)); V2 = os.path.dirname(HERE)
sys.path.insert(0, V2); sys.path.insert(0, os.path.join(V2, '..'))
import bpy, math
from b_common import collection, reset_scene
import v2_hand2 as H
sc = reset_scene()
coll = collection('Hand')
parts = H.build(coll)
ao, ob = parts['rig'], parts['mesh']
bpy.context.view_layer.update()
H.export_model(os.path.join(HERE, 'model.npz'), ob, ao)
dg = bpy.context.evaluated_depsgraph_get()
xs = [v.co.x for v in ob.data.vertices]; zs = [v.co.z for v in ob.data.vertices]; ys = [v.co.y for v in ob.data.vertices]
print('MESH dims x %.3f..%.3f  y %.3f..%.3f  z %.3f..%.3f' % (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)), 'verts', len(xs))
for n in ao.data.bones:
    print('BONE', n.name, tuple(round(c, 4) for c in n.head_local), tuple(round(c, 4) for c in n.tail_local))
# quick look
import sys as _s
bpy.ops.object.light_add(type='SUN', location=(0, -1, 1)); sun = bpy.context.object; sun.data.energy = 3; sun.rotation_euler = (math.radians(50), 0, math.radians(20))
w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.3, 0.3, 0.3, 1); sc.world = w
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 50
cam.location = (0.0, -0.9, -0.05); cam.rotation_euler = (math.radians(90), 0, 0)
sc.render.engine = 'CYCLES'; sc.cycles.samples = 24; sc.render.resolution_x = 900; sc.render.resolution_y = 700
sc.cycles.device = 'GPU'
pr = bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type = 'OPTIX'; pr.refresh_devices()
for d in pr.devices: d.use = (d.type == 'OPTIX')
sc.render.filepath = os.path.join(HERE, 'rest_back.png'); bpy.ops.render.render(write_still=True)
cam.location = (0.0, 0.9, -0.05); cam.rotation_euler = (math.radians(90), 0, math.radians(180))
sc.render.filepath = os.path.join(HERE, 'rest_palm.png'); bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'asset.blend'))
