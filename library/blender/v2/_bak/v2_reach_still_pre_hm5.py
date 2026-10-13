"""Render the V2 scene with the fitted reaching hand+sleeve (static fitted camera = frame 1 of library_v2.blend).

  blender -b library_v2.blend -P v2_reach_still.py -- --jobs fit_14.json::out14.png[,fit_28.json::out28.png] [--res 1280x720] [--samples 128]
                                                      [--model hand_track/model_tune.json] [--mirror]
A fit json has {"p": {...fit2 parameter dict...}}.  Output = raw 16-bit PNG, graded afterwards with grade_v2.py.
"""
import sys, os, math, time, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..')); sys.path.insert(0, os.path.join(HERE, 'hand_track'))
import bpy
import numpy as np
from mathutils import Matrix
import v2_render
import v2_hand2 as H

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--jobs', required=True)
ap.add_argument('--res', default='1280x720'); ap.add_argument('--samples', type=int, default=128)
ap.add_argument('--mirror', action='store_true')
ap.add_argument('--nosleeve', action='store_true')
ap.add_argument('--rim', type=float, default=0.0, help='energy of a hand-only warm top/rim light (light-linked to the hand + sleeve)')
ap.add_argument('--rimpos', default='0.15,-0.35,0.62')
a = ap.parse_args(argv)
sc = bpy.context.scene

# drop the old (hidden) V1 hand rig, add the new one
old = bpy.data.collections.get('Hand_Rig_Hidden')
if old:
    for o in list(old.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(old)
coll = bpy.data.collections.new('Hand_V2'); sc.collection.children.link(coll)
parts = H.build(coll, sleeve=not a.nosleeve)
ao = parts['rig']
if a.mirror:
    pass
if a.rim > 0:
    ld = bpy.data.lights.new('HandRim', 'AREA'); ld.energy = a.rim; ld.size = 0.35; ld.color = (1.0, 0.78, 0.55)
    lo = bpy.data.objects.new('HandRim', ld); sc.collection.objects.link(lo)
    lo.location = tuple(float(v) for v in a.rimpos.split(','))
    from mathutils import Vector
    lo.rotation_euler = (Vector((0.15, -0.1, 0.12)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
    lo.light_linking.receiver_collection = coll
# static camera = frame 1
sc.frame_set(1)
cam = sc.camera
if cam.animation_data:
    cam.animation_data_clear()
w, h = (int(v) for v in a.res.split('x'))
v2_render.setup_render(sc, w, h, a.samples)
BONE_OF = {'m1z': ('middle.01', 2), 'r1z': ('ring.01', 2), 'p1z': ('pinky.01', 2), 'i1x': ('index.01', 0), 'i1z': ('index.01', 2), 'i2': ('index.02', 0), 'i3': ('index.03', 0),
           'm1': ('middle.01', 0), 'm2': ('middle.02', 0), 'm3': ('middle.03', 0),
           'r1': ('ring.01', 0), 'r2': ('ring.02', 0), 'r3': ('ring.03', 0),
           'p1': ('pinky.01', 0), 'p2': ('pinky.02', 0), 'p3': ('pinky.03', 0),
           't1x': ('thumb.01', 0), 't1z': ('thumb.01', 2), 't2': ('thumb.02', 0), 't3': ('thumb.03', 0),
           'hx': ('hand', 0), 'hy': ('hand', 1), 'hz': ('hand', 2)}


def world_mat(p):
    el, az, ro = math.radians(p['elev']), math.radians(p['azim']), math.radians(p['roll'])
    e = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    xc = np.cross([0, 0, 1.0], e); xc /= np.linalg.norm(xc)
    yc = np.cross(e, xc)
    c, s = math.cos(ro), math.sin(ro)
    Rz = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    R = np.stack([xc, yc, e], 1) @ Rz
    M = np.eye(4); M[:3, :3] = R * p['s']; M[:3, 3] = [p['tx'], p['ty'], p['tz']]
    return Matrix(M.tolist())


def pose(p):
    ao.matrix_world = world_mat(p) @ (Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0)) if a.mirror else Matrix.Identity(4))
    eul = {}
    for k, (b, ax) in BONE_OF.items():
        eul.setdefault(b, [0.0, 0.0, 0.0])[ax] = math.radians(p.get(k, 0.0))
    for nm in H.BONES:
        pb = ao.pose.bones[nm]
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = eul.get(nm, [0, 0, 0])
    bpy.context.view_layer.update()


for job in a.jobs.split(','):
    src, out = job.split('::')
    p = json.load(open(src))['p']
    pose(p)
    sc.render.filepath = out
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print('REACH STILL %s %.1fs' % (out, time.time() - t0))
