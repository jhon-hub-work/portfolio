"""HM5 hand render: two layers so the books stay exactly as sharp as before and only the hand + sleeve get blur.

  blender -b library_v2.blend -P v2_reach_hm5.py -- --jobs hm5/jobs.json [--res 1280x720] [--samples 128] [--only f14] [--layers B,H]

jobs.json = list of {"name": "f14", "cur": fit.json, "prev": fit.json|null, "next": fit.json|null, "shutter": 0.4, "fstop": 1.8, "focus": 1.1, "out": "abs/prefix"}
  layer B  (<out>_B.png) : the scene with the hand + sleeve invisible to the camera but still casting shadows / bounce light  (book sharpness unchanged)
  layer H  (<out>_H.png) : hand + sleeve only on a transparent film (everything else is a holdout), with Cycles motion blur between the prev / cur / next
                           poses and a depth-of-field override (fstop / focus distance) that makes the near hand slightly soft.
  --layers B,H,N : N = old-style single pass (no blur) for A/B checks.   Composite + grade: hm5/comp.py
"""
import sys, os, math, time, json, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..')); sys.path.insert(0, os.path.join(HERE, 'hand_track'))
import bpy
import numpy as np
from mathutils import Matrix, Vector
import v2_render
import v2_hand2 as H

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--jobs', required=True)
ap.add_argument('--res', default='1280x720'); ap.add_argument('--samples', type=int, default=128)
ap.add_argument('--only', default='')
ap.add_argument('--layers', default='B,H')
ap.add_argument('--rim', type=float, default=10.0)
ap.add_argument('--rimpos', default='0.0,0.25,0.65')
ap.add_argument('--border', default='', help='x0,y0,x1,y1 as fractions of the frame (origin top-left): render only that crop (for macro checks at high --res)')
a = ap.parse_args(argv)
sc = bpy.context.scene

old = bpy.data.collections.get('Hand_Rig_Hidden')
if old:
    for o in list(old.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(old)
coll = bpy.data.collections.new('Hand_V2'); sc.collection.children.link(coll)
parts = H.build(coll, sleeve=True)
ao = parts['rig']
hand_objs = [o for o in coll.objects if o != ao]
sleeve_ob = parts['sleeve']
skin_objs = [o for o in hand_objs if o != sleeve_ob]
if a.rim > 0:
    ld = bpy.data.lights.new('HandRim', 'AREA'); ld.energy = a.rim; ld.size = 0.35; ld.color = (1.0, 0.78, 0.55)
    lo = bpy.data.objects.new('HandRim', ld); sc.collection.objects.link(lo)
    lo.location = tuple(float(v) for v in a.rimpos.split(','))
    lo.rotation_euler = (Vector((0.15, -0.1, 0.12)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
    lo.light_linking.receiver_collection = coll
sc.frame_set(1)
cam = sc.camera
if cam.animation_data:
    cam.animation_data_clear()
w, h = (int(v) for v in a.res.split('x'))
v2_render.setup_render(sc, w, h, a.samples)
if a.border:
    x0, y0, x1, y1 = (float(v) for v in a.border.split(','))
    r = sc.render
    r.use_border = True; r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = x0, x1, 1 - y1, 1 - y0
dof0 = (cam.data.dof.use_dof, cam.data.dof.aperture_fstop, cam.data.dof.focus_object, cam.data.dof.focus_distance)
others = [o for o in sc.objects if o not in hand_objs and o != ao and o.type in ('MESH', 'CURVE', 'SURFACE', 'META', 'FONT', 'CURVES', 'POINTCLOUD', 'VOLUME', 'GREASEPENCIL')]

BONE_OF = {'m1z': ('middle.01', 2), 'r1z': ('ring.01', 2), 'p1z': ('pinky.01', 2), 'i1x': ('index.01', 0), 'i1z': ('index.01', 2), 'i2': ('index.02', 0), 'i3': ('index.03', 0),
           'm1': ('middle.01', 0), 'm2': ('middle.02', 0), 'm3': ('middle.03', 0),
           'r1': ('ring.01', 0), 'r2': ('ring.02', 0), 'r3': ('ring.03', 0),
           'p1': ('pinky.01', 0), 'p2': ('pinky.02', 0), 'p3': ('pinky.03', 0),
           't1x': ('thumb.01', 0), 't1z': ('thumb.01', 2), 't2': ('thumb.02', 0), 't3': ('thumb.03', 0),
           'hx': ('hand', 0), 'hy': ('hand', 1), 'hz': ('hand', 2)}
MIR = Matrix.Diagonal((-1.0, 1.0, 1.0, 1.0))


def world_mat(p):
    el, az, ro = math.radians(p['elev']), math.radians(p['azim']), math.radians(p['roll'])
    e = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
    xc = np.cross([0, 0, 1.0], e); xc /= np.linalg.norm(xc)
    yc = np.cross(e, xc)
    c, s = math.cos(ro), math.sin(ro)
    Rz = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    R = np.stack([xc, yc, e], 1) @ Rz
    M = np.eye(4); M[:3, :3] = R * p['s']; M[:3, 3] = [p['tx'], p['ty'], p['tz']]
    return Matrix(M.tolist()) @ MIR


def pose(p, frame=None):
    """frame None = just set the pose; else key it at that frame (loc / quat / scale of the armature + every pose bone)"""
    mw = world_mat(p)
    loc, rot, scl = mw.decompose()
    ao.rotation_mode = 'QUATERNION'
    if frame is not None and getattr(pose, 'last_q', None) is not None and rot.dot(pose.last_q) < 0:
        rot = -rot
    pose.last_q = rot.copy()
    ao.location, ao.rotation_quaternion, ao.scale = loc, rot, scl
    eul = {}
    for k, (b, ax) in BONE_OF.items():
        eul.setdefault(b, [0.0, 0.0, 0.0])[ax] = math.radians(p.get(k, 0.0))
    for nm in H.BONES:
        pb = ao.pose.bones[nm]
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = eul.get(nm, [0, 0, 0])
    if frame is not None:
        ao.keyframe_insert('location', frame=frame); ao.keyframe_insert('rotation_quaternion', frame=frame); ao.keyframe_insert('scale', frame=frame)
        for nm in H.BONES:
            ao.pose.bones[nm].keyframe_insert('rotation_euler', frame=frame)
    bpy.context.view_layer.update()


def linear_all():
    ad = ao.animation_data
    if not ad or not ad.action:
        return
    try:
        fcs = list(ad.action.fcurves)
    except Exception:
        fcs = []
        for layer in ad.action.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    fcs += list(cb.fcurves)
    for fc in fcs:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'


def set_layer(kind, jb):
    for o in hand_objs:
        o.visible_camera = True; o.is_holdout = False
    for o in others:
        o.is_holdout = False
    sc.render.film_transparent = False
    sc.render.use_motion_blur = False
    cam.data.dof.use_dof, cam.data.dof.aperture_fstop, cam.data.dof.focus_object, cam.data.dof.focus_distance = dof0
    sc.render.image_settings.color_mode = 'RGB'
    if kind == 'B':
        for o in hand_objs:
            o.visible_camera = False
    elif kind in ('H', 'S'):
        # H = skin only (sleeve + scene holdout), S = sleeve only (skin + scene holdout); both on a transparent film
        keep = skin_objs if kind == 'H' else [sleeve_ob]
        for o in others + [o for o in hand_objs if o not in keep]:
            o.is_holdout = True
        sc.render.film_transparent = True
        sc.render.image_settings.color_mode = 'RGBA'
        pre = '' if kind == 'H' else 's'
        cam.data.dof.use_dof = True; cam.data.dof.focus_object = None
        cam.data.dof.focus_distance = float(jb.get(pre + 'focus', 1.1)); cam.data.dof.aperture_fstop = float(jb.get(pre + 'fstop', 1.8))
        sh = float(jb.get(pre + 'shutter', jb.get('shutter', 0)))
        if sh > 0:
            sc.render.use_motion_blur = True
            sc.render.motion_blur_shutter = sh
            sc.render.motion_blur_position = 'CENTER'


jobs = json.load(open(a.jobs))
for jb in jobs:
    if a.only and jb['name'] != a.only:
        continue
    P = json.load(open(jb['cur']))['p']
    Pp = json.load(open(jb['prev']))['p'] if jb.get('prev') else None
    Pn = json.load(open(jb['next']))['p'] if jb.get('next') else None
    for kind in a.layers.split(','):
        # reset animation, set pose at frame 1
        if ao.animation_data:
            ao.animation_data_clear()
        pose.last_q = None
        sc.frame_set(1)
        if kind in ('H', 'S') and jb.get('shutter', 0) > 0 and Pp and Pn:
            pose(Pp, 0); pose(P, 1); pose(Pn, 2); linear_all(); sc.frame_set(1)
        else:
            pose(P)
        set_layer(kind, jb)
        out = '%s_%s.png' % (jb['out'], kind)
        sc.render.filepath = out
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        print('HM5 %s %s %.1fs' % (jb['name'], kind, time.time() - t0))
