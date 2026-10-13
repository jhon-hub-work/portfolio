"""Re-imports a GLB into a fresh Blender and compares object / bone world positions with the source scenes' baked probes
(work/clip_<mode>.json) at several frames per clip.

  blender -b -P verify_glb.py -- --glb work/test_anim.glb [--report work/verify_report.json]
"""
import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Vector, Matrix, Quaternion
from exp_common import WORK, BOOKS

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--glb', required=True)
ap.add_argument('--report', default=os.path.join(WORK, 'verify_report.json'))
a = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a.glb)
sc = bpy.context.scene
sc.render.fps = 24
clips = {m: json.load(open(os.path.join(WORK, 'clip_%s.json' % m))) for m in ('green', 'blue', 'red')}
rig = bpy.data.objects.get('HandRig')
print('VERIFY objects', sorted(o.name for o in bpy.data.objects if o.type in ('ARMATURE', 'EMPTY'))[:12])
print('VERIFY actions', [x.name for x in bpy.data.actions])
if rig is None:
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    print('VERIFY no HandRig; armatures', [o.name for o in arms])
    rig = arms[0]
books = {n: bpy.data.objects[n] for n in BOOKS}
animated = [rig] + list(books.values())
print('VERIFY rig anim', rig.animation_data and [(t.name, [s.action.name for s in t.strips]) for t in rig.animation_data.nla_tracks],
      rig.animation_data and rig.animation_data.action)


REST = {}
for ob in animated:
    REST[ob.name] = (ob.location.copy(), ob.rotation_mode, ob.rotation_quaternion.copy(), ob.rotation_euler.copy(), ob.scale.copy())
BREST = {pb.name: (pb.location.copy(), pb.rotation_mode, pb.rotation_quaternion.copy(), pb.rotation_euler.copy(), pb.scale.copy()) for pb in rig.pose.bones}


# the importer leaves the first clip's frame-1 values on the objects: take the books' rest from the glTF nodes instead
import struct
_b = open(a.glb, 'rb').read()
_j = json.loads(_b[20:20 + struct.unpack('<I', _b[12:16])[0]])
for _n in _j['nodes']:
    if _n.get('name') in books and ('translation' in _n or 'rotation' in _n):
        t = _n.get('translation', [0, 0, 0]); q = _n.get('rotation', [0, 0, 0, 1])
        ob = books[_n['name']]
        l, rm, qq, e, sc_ = REST[ob.name]
        REST[ob.name] = (Vector((t[0], -t[2], t[1])), 'QUATERNION', Quaternion((q[3], q[0], -q[2], q[1])), e, sc_)


def reset():
    for ob in animated:
        l, rm, q, e, sc_ = REST[ob.name]
        ob.location = l; ob.rotation_mode = rm; ob.rotation_quaternion = q; ob.rotation_euler = e; ob.scale = sc_
    for pb in rig.pose.bones:
        l, rm, q, e, sc_ = BREST[pb.name]
        pb.location = l; pb.rotation_mode = rm; pb.rotation_quaternion = q; pb.rotation_euler = e; pb.scale = sc_


def play(clip, f):
    """Evaluate frame f (1-based source frame) of clip: pick the clip's NLA track, drive by frame."""
    for ob in animated:
        ad = ob.animation_data
        if not ad:
            continue
        ad.action = None
    reset()
    for ob in animated:
        ad = ob.animation_data
        if not ad:
            continue
        for t in ad.nla_tracks:
            t.mute = (t.name != 'grab_' + clip) and not t.name.endswith('grab_' + clip)
    sc.frame_set(int(f))                       # importer puts each strip at frame 1 (action time 0 = source frame 1)


nail_names = ['Nail_index', 'Nail_middle', 'Nail_ring', 'Nail_pinky', 'Nail_thumb']
report = {}
FR = {'green': [1, 14, 40, 56, 78, 94, 113, 132, 151, 180, 204], 'red': [1, 14, 40, 56, 78, 94, 113, 132, 151, 180, 204],
      'blue': [1, 14, 40, 56, 78, 94, 113, 132, 151, 177, 200, 228]}
for clip, d in clips.items():
    worst = dict(bone=0.0, book=0.0, book_rot=0.0, nail=0.0, hand_bbox=0.0)
    for f in FR[clip]:
        play(clip, f)
        dg = bpy.context.evaluated_depsgraph_get()
        bpy.context.view_layer.update()
        i = f - 1
        for bn, rows in d['probe']['bone_head'].items():
            pb = rig.pose.bones.get(bn)
            if pb is None:
                continue
            p = rig.matrix_world @ pb.head
            worst['bone'] = max(worst['bone'], (p - Vector(rows[i])).length)
        for bn in BOOKS:
            ob = books[bn]
            M = ob.matrix_world
            l, q, s = d['books'][bn + '_pages'][i]
            worst['book'] = max(worst['book'], (M.translation - Vector(l)).length)
            if f in (1, 132) and os.environ.get('VDEBUG'):
                print('VDBG', clip, f, bn, [round(c, 4) for c in M.translation], [round(c, 4) for c in l], ob.parent and ob.parent.name)
            dq = Quaternion(q).rotation_difference(M.to_quaternion()).angle
            worst['book_rot'] = max(worst['book_rot'], min(dq, 6.2832 - dq))
        hob = bpy.data.objects.get('Hand')
        if hob is not None and 'hand_bbox' in d['probe']:
            he = hob.evaluated_get(dg); hm = he.to_mesh()
            pts = [he.matrix_world @ v_.co for v_ in hm.vertices]
            lo = [min(p[k] for p in pts) for k in range(3)]; hi = [max(p[k] for p in pts) for k in range(3)]
            he.to_mesh_clear()
            ref = d['probe']['hand_bbox'][i]
            worst['hand_bbox'] = max(worst['hand_bbox'], max(abs(lo[k] - ref[0][k]) for k in range(3)), max(abs(hi[k] - ref[1][k]) for k in range(3)))
        for nn in nail_names:
            ob = bpy.data.objects.get(nn)
            if ob is None:
                continue
            e = ob.evaluated_get(dg)
            me = e.to_mesh()
            c = sum((e.matrix_world @ v.co for v in me.vertices), Vector()) / len(me.vertices)
            e.to_mesh_clear()
            worst['nail'] = max(worst['nail'], (c - Vector(d['probe']['nail'][nn][i])).length)
    report[clip] = {k: round(v * (1000 if k != 'book_rot' else 57.2958), 4) for k, v in worst.items()}   # mm, degrees
    print('VERIFY %s max error: bone head %.3f mm, book origin %.3f mm, book rotation %.4f deg, nail centroid %.3f mm, hand mesh bbox %.2f mm' % (
        clip, report[clip]['bone'], report[clip]['book'], report[clip]['book_rot'], report[clip]['nail'], report[clip].get('hand_bbox', 0)))
json.dump(report, open(a.report, 'w'), indent=1)
