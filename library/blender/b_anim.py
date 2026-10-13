"""Animations on the master shot.

  grab_green : reach -> think (curl, tap) -> hook -> tilt 20 deg on the tail -> grip -> lift + slide out  (204 f)
  grab_blue  : same grab on BLUE; red reacts as a rigid body (b_physics)                                   (228 f)
Reference curves here (reach, think, tap) are the solver's prior; the contact physics is in b_physics.py.
24 fps. Frame 94 (F_HOOK) is the master hook pose (the still lookdev_v5 is rendered there).
"""
import bpy, math
import numpy as np
from mathutils import Vector, Matrix, Euler
from b_hand import POSE
import b_books

F_ENTER0, F_STOP, F_THINK_END, F_HOOK, F_TILT_END, F_PULL_END = 14, 56, 78, 94, 113, 151
F_END = {'green': 204, 'blue': 228, 'red': 204}

OPEN = {'hand': dict(x=-8, y=-6, z=14),
        'index.01': dict(x=-6, z=-10), 'index.02': dict(x=6), 'index.03': dict(x=8),
        'middle.01': dict(x=12, z=1), 'middle.02': dict(x=16), 'middle.03': dict(x=10),
        'ring.01': dict(x=18, z=5), 'ring.02': dict(x=22), 'ring.03': dict(x=12),
        'pinky.01': dict(x=24, z=10), 'pinky.02': dict(x=28), 'pinky.03': dict(x=14),
        'thumb.01': dict(x=4, z=-14), 'thumb.02': dict(x=6), 'thumb.03': dict(x=6)}
REACH = {'hand': dict(x=-14, y=-8, z=17),
         'index.01': dict(x=-2, z=-12), 'index.02': dict(x=10), 'index.03': dict(x=22),
         'middle.01': dict(x=26, z=1), 'middle.02': dict(x=38), 'middle.03': dict(x=24),
         'ring.01': dict(x=44, z=5), 'ring.02': dict(x=56), 'ring.03': dict(x=30),
         'pinky.01': dict(x=52, z=10), 'pinky.02': dict(x=62), 'pinky.03': dict(x=34),
         'thumb.01': dict(x=14, z=2), 'thumb.02': dict(x=10), 'thumb.03': dict(x=8)}
HOOK = POSE

OFF_START = Vector((0.52, -0.012, 0.030))
OFF_STOP = Vector((0.075, -0.022, 0.040))


def smooth(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)


def ease_out(t):
    t = max(0.0, min(1.0, t)); return 1 - (1 - t) ** 3


def tap_win(f, a=63.0, b=77.0):
    """Smooth 0-1-0 window for the spine tap (raised cosine, zero velocity at the edges)."""
    if f <= a or f >= b:
        return 0.0
    return 0.5 * (1 - math.cos(2 * math.pi * (f - a) / (b - a)))


def bump(f, c, w):
    return math.exp(-((f - c) / w) ** 2)


def lerp(a, b, t):
    return a + (b - a) * t


def blend_pose(A, B, t):
    out = {}
    for k in set(A) | set(B):
        a, b = A.get(k, {}), B.get(k, {})
        out[k] = {ax: lerp(a.get(ax, 0.0), b.get(ax, 0.0), t) for ax in ('x', 'y', 'z')}
    return out


def pose_at(f):
    if f < F_STOP:
        p = blend_pose(OPEN, REACH, smooth((f - F_ENTER0) / (F_STOP - F_ENTER0)))
    elif f < F_THINK_END:
        # "thinking": every term starts and ends with zero velocity, so the hand never jerks
        p = blend_pose(REACH, REACH, 0)
        u = (f - F_STOP) / (F_THINK_END - F_STOP)
        curl = 7 * math.sin(2 * math.pi * u) * math.sin(math.pi * u)      # fingers curl, then uncurl
        for fn in ('middle', 'ring', 'pinky'):
            for seg in ('01', '02'):
                p['%s.%s' % (fn, seg)]['x'] += curl * (1.0 if seg == '02' else 0.6)
        tap = tap_win(f)
        p['index.01']['x'] += 8 * tap + 2 * math.sin(math.pi * u) ** 2
        p['index.02']['x'] += 14 * tap
        p['index.03']['x'] += 6 * tap
        p['hand']['z'] += 4 * math.sin(math.pi * u) ** 2 - 2 * smooth(u)  # slight wrist tilt, as if reading the title
        p['hand']['x'] += 3 * math.sin(math.pi * u) ** 2
    elif f <= F_HOOK:
        p = blend_pose(pose_at(F_THINK_END - 0.01), HOOK, smooth((f - F_THINK_END) / (F_HOOK - F_THINK_END)))
    else:
        p = blend_pose(HOOK, HOOK, 0)
        pull = smooth((f - F_HOOK) / (F_PULL_END - F_HOOK))
        p['index.01']['x'] += 5 * pull
        p['index.02']['x'] += 8 * pull
        p['index.03']['x'] += 6 * pull
        settle = smooth((f - F_PULL_END) / 20.0)
        p['index.02']['x'] -= 3 * settle
        p['middle.02']['x'] += 2 * math.sin((f - F_PULL_END) * 0.12) * settle
    return p


def root_offset(f):
    if f <= F_ENTER0:
        return OFF_START.copy()
    if f < F_STOP:
        t = ease_out((f - F_ENTER0) / (F_STOP - F_ENTER0))
        o = OFF_START.lerp(OFF_STOP, t)
        o.z += 0.030 * math.sin(math.pi * min(1.0, (f - F_ENTER0) / (F_STOP - F_ENTER0)))
        return o
    if f < F_THINK_END:
        u = (f - F_STOP) / (F_THINK_END - F_STOP)
        o = OFF_STOP.copy()
        s2 = math.sin(math.pi * u) ** 2                                     # zero velocity at both ends
        o += Vector((0.004 * s2 * math.cos(math.pi * u), 0.0, 0.003 * s2))  # small hover drift
        o -= Vector((0.010, 0.0, 0.004)) * tap_win(f)                       # lean in for the tap, then back
        o.x -= 0.006 * smooth(u)
        return o
    if f < F_HOOK:
        u = smooth((f - F_THINK_END) / (F_HOOK - F_THINK_END))
        a = root_offset(F_THINK_END - 0.01)
        mid = Vector((0.020, -0.012, 0.010))
        if u < 0.6:
            return a.lerp(mid, smooth(u / 0.6))
        return mid.lerp(Vector((0, 0, 0)), smooth((u - 0.6) / 0.4))
    return Vector((0, 0, 0))


def build_animation(hand, books, cam, cam_loc, mode, scene_end=None):
    import b_physics
    scene = bpy.context.scene
    n_end = F_END[mode]
    scene.frame_start, scene.frame_end = 1, n_end
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = 'LINEAR'
    info = b_physics.build_grab(hand, books, mode, scene)
    act_name = 'grab_' + mode
    hand['rig'].animation_data.action.name = act_name
    book = books[{'green': 'Book2_Moving', 'blue': 'Book1_Code', 'red': 'Book3_Untold'}[mode]]
    book.animation_data.action.name = act_name + '_book'
    if mode == 'blue':
        books['Book3_Untold'].animation_data.action.name = 'red_tip'
    # camera: gentle push-in that arrives exactly on the master camera at the hook frame
    a = math.radians(-34.0)
    back = Vector((math.sin(a), -math.cos(a), 0.0))                      # away from the scene
    cam.animation_data_create()
    cam.animation_data.action = bpy.data.actions.new(act_name + '_cam')
    for f in (1, F_HOOK, n_end):
        t = 1.0 - ease_out((f - 1) / (F_HOOK - 1)) if f <= F_HOOK else 0.0
        cam.location = Vector(cam_loc) + back * 0.045 * t
        cam.keyframe_insert('location', frame=f)
    cam.location = cam_loc
    prefs.keyframe_new_interpolation_type = 'BEZIER'
    scene.frame_set(F_HOOK)
    return info
