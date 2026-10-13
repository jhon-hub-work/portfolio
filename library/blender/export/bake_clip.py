"""Samples one built animation scene (green|blue|red .blend) into plain per-frame data (no constraints / drivers):
HandRig world TRS, every pose bone's basis, the three hero books' world TRS, plus probe points for the GLB re-import check.

  blender -b work/green.blend -P bake_clip.py -- --mode green --out work/clip_green.json
"""
import sys, json, argparse
import bpy
from mathutils import Matrix, Vector

argv = sys.argv[sys.argv.index('--') + 1:]
ap = argparse.ArgumentParser()
ap.add_argument('--mode', required=True)
ap.add_argument('--out', required=True)
a = ap.parse_args(argv)

sc = bpy.context.scene
# the fire sim reads GBs of vdb per frame change: this pass only needs transforms
for ob in list(bpy.data.objects):
    if ob.name.startswith(('Fire_Domain', 'Fire_Flow', 'Fire_Spot', 'Spark_')):
        bpy.data.objects.remove(ob, do_unlink=True)

rig = bpy.data.objects['HandRig']
BOOKS = ['Book1_Code', 'Book2_Moving', 'Book3_Untold']
PAGES = [b + '_pages' for b in BOOKS]
NAILS = ['Nail_index', 'Nail_middle', 'Nail_ring', 'Nail_pinky', 'Nail_thumb']
end = sc.frame_end
fr = list(range(1, end + 1))


def trs(m):
    l, q, s = m.decompose()
    return [list(l), [q.w, q.x, q.y, q.z], list(s)]


out = dict(mode=a.mode, end=end, fps=sc.render.fps, frames=fr, rig=[], bones={}, books={}, pages_rel={}, v0={},
           probe=dict(bone_head={}, bone_tail={}, bbox={}, nail={}))
for pb in rig.pose.bones:
    out['bones'][pb.name] = []
    out['probe']['bone_head'][pb.name] = []
    out['probe']['bone_tail'][pb.name] = []
for n in BOOKS + PAGES:
    out['books'][n] = []
    out['probe']['bbox'][n] = []
for n in NAILS:
    out['probe']['nail'][n] = []
out['probe']['hand_bbox'] = []
for n in BOOKS:
    out['v0'][n] = list(bpy.data.objects[n].data.vertices[0].co)

dg = bpy.context.evaluated_depsgraph_get()
for f in fr:
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    out['rig'].append(trs(rig.matrix_world))
    for pb in rig.pose.bones:
        out['bones'][pb.name].append(trs(pb.matrix_basis))
        out['probe']['bone_head'][pb.name].append(list(rig.matrix_world @ pb.head))
        out['probe']['bone_tail'][pb.name].append(list(rig.matrix_world @ pb.tail))
    for n in BOOKS + PAGES:
        ob = bpy.data.objects[n]
        mw = ob.matrix_world
        out['books'][n].append(trs(mw))
        out['probe']['bbox'][n].append([list(mw @ Vector(c)) for c in ob.bound_box])
    hv = bpy.data.objects['Hand'].evaluated_get(dg); hm = hv.to_mesh()
    pts = [hv.matrix_world @ v.co for v in hm.vertices]
    out['probe']['hand_bbox'].append([[min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]])
    hv.to_mesh_clear()
    for n in NAILS:
        ob = bpy.data.objects[n].evaluated_get(dg)
        me = ob.to_mesh()
        mw = ob.matrix_world
        c = sum((mw @ v.co for v in me.vertices), Vector()) / len(me.vertices)
        out['probe']['nail'][n].append(list(c))
        ob.to_mesh_clear()
# pages relative to their shell at frame 1 (checked against the base scene)
sc.frame_set(1)
for n in BOOKS:
    sh, pg = bpy.data.objects[n], bpy.data.objects[n + '_pages']
    out['pages_rel'][n] = [list(r) for r in (sh.matrix_world.inverted() @ pg.matrix_world)]
json.dump(out, open(a.out, 'w'))
print('BAKE_CLIP', a.mode, 'frames', end, '->', a.out)
