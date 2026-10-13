import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from exp_common import WORK
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[sys.argv.index('--')+1])
sc = bpy.context.scene
print('VOFF fps', sc.render.fps, 'frame range', sc.frame_start, sc.frame_end)
rig = bpy.data.objects['HandRig']
act = bpy.data.actions['grab_green']
for fc in list(act.fcurves)[:3] if hasattr(act, 'fcurves') else []:
    print('VOFF fc', fc.data_path, fc.array_index, [tuple(round(c, 3) for c in k.co) for k in fc.keyframe_points[:3]])
d = json.load(open(os.path.join(WORK, 'clip_green.json')))
for ad in [rig.animation_data]:
    ad.action = None
    for t in ad.nla_tracks:
        t.mute = (t.name != 'grab_green')
        for s in t.strips: print('VOFF strip', t.name, s.frame_start, s.frame_end, s.action.frame_range[:])
f = 100
for off in (-2, -1, 0, 1, 2):
    sc.frame_set(f + off)
    bpy.context.view_layer.update()
    errs = []
    for bn in ('hand', 'index.03', 'thumb.03'):
        pb = rig.pose.bones[bn]
        p = rig.matrix_world @ pb.head
        errs.append((p - Vector(d['probe']['bone_head'][bn][f - 1])).length * 1000)
    print('VOFF frame', f + off, 'err mm', [round(e, 2) for e in errs])
