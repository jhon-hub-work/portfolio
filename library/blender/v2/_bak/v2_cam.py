"""V2 camera: GIF framing (eye level, ~33 deg off the shelf direction, 45 mm, shallow DOF focused on the blue hero book),
a loop-friendly 5 s drift (out and back, cosine eased) and a looping flicker for the flames / candles."""
import sys, os, math, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bpy
from mathutils import Vector
import v2_cfg as C
from v2_room import cam_basis

FPS = 24
LOOP = 120            # frames per drift cycle = 5 s
DRIFT_SIDE = 0.022    # m, sideways (along the camera right vector, towards the shelf) at the peak of the arc
DRIFT_PUSH = 0.012    # m, push-in along the optical axis at the peak
DRIFT_YAW = 0.0       # extra yaw handled by the look-at below


def build_camera(coll):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Camera', cd)
    coll.objects.link(cam)
    sc.camera = cam
    cd.sensor_width = 36.0
    cd.lens = C.CAM['lens']
    cd.shift_y = C.CAM['shift_y']
    cd.clip_start = 0.05
    c0, a, r = cam_basis()
    cam.location = c0
    cam.rotation_euler = (math.radians(90), 0, math.radians(90 - C.CAM['theta']))
    fo = bpy.data.objects.new('FocusTarget', None)
    coll.objects.link(fo)
    fo.location = C.CAM['focus']
    cd.dof.use_dof = True
    cd.dof.focus_object = fo
    cd.dof.aperture_fstop = C.CAM['fstop']
    cd.dof.aperture_blades = 0
    return cam, fo


def drift(cam, fo):
    """Out-and-back arc: C(t) = C0 + s(t) * (side * r + push * a), always aimed at the same far point so the parallax reads."""
    c0, a, r = cam_basis()
    fp = Vector(C.CAM['focus'])
    depth = (fp - c0).dot(a)
    tgt = c0 + a * depth
    sc = bpy.context.scene
    sc.frame_start, sc.frame_end = 1, LOOP
    for f in range(1, LOOP + 1):
        s = 0.5 * (1 - math.cos(2 * math.pi * (f - 1) / LOOP))
        pos = c0 + (r * DRIFT_SIDE + a * DRIFT_PUSH) * s
        d = tgt - pos
        yaw = math.atan2(-d.x, d.y)      # camera looks along (-sin yaw, cos yaw)
        cam.location = pos
        cam.rotation_euler = (math.radians(90), 0, yaw)
        cam.keyframe_insert('location', frame=f)
        cam.keyframe_insert('rotation_euler', index=2, frame=f)
    # keep it perfectly loopable: smooth, no extrapolation drift
    sc.frame_set(1)


def _flick(f, seed):
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 2 * math.pi) for _ in range(4)]
    t = (f - 1) / LOOP * 2 * math.pi
    return 1 + 0.16 * math.sin(5 * t + ph[0]) + 0.11 * math.sin(9 * t + ph[1]) + 0.07 * math.sin(17 * t + ph[2]) + 0.04 * math.sin(23 * t + ph[3])


def animate_fire(room):
    """Periodic flicker (integer cycles per loop) on flame emission, flame sway and the fire / candle lights."""
    for fl, st_node, sd in room['flames']:
        base = st_node.inputs[1].default_value
        sx, sz = fl.scale.x, fl.scale.z
        for f in range(1, LOOP + 1, 2):
            k = _flick(f, sd)
            st_node.inputs[1].default_value = base * (0.8 + 0.2 * k) * k
            st_node.inputs[1].keyframe_insert('default_value', frame=f)
            k2 = _flick(f, sd + 50)
            fl.scale = (sx * (1 + 0.10 * (k2 - 1)), sx * (1 - 0.06 * (k2 - 1)), sz * (1 + 0.28 * (k2 - 1)))
            fl.keyframe_insert('scale', frame=f)
            fl.rotation_euler = (0.05 * (k - 1), 0.07 * (k2 - 1), 0)
            fl.keyframe_insert('rotation_euler', frame=f)
    for fl, st_node, i, plo in room['candles']:
        base = st_node.inputs[1].default_value
        e0 = plo.data.energy
        for f in range(1, LOOP + 1, 3):
            k = _flick(f, 70 + i)
            st_node.inputs[1].default_value = base * (0.85 + 0.15 * k)
            st_node.inputs[1].keyframe_insert('default_value', frame=f)
            plo.data.energy = e0 * (0.85 + 0.15 * k)
            plo.data.keyframe_insert('energy', frame=f)
    for key in ('fire_in', 'fire_pt'):
        ob = room[key][0] if isinstance(room[key], tuple) else room[key]
        ld = ob.data
        e0 = ld.energy
        for f in range(1, LOOP + 1, 2):
            ld.energy = e0 * (0.85 + 0.15 * _flick(f, 90 + len(key)))
            ld.keyframe_insert('energy', frame=f)
