"""Turns the baked per-frame clip data (work/clip_<mode>.json, from bake_clip.py) into plain keyed actions on HandRig and the
hero books, one NLA track per clip (grab_red / grab_blue / grab_green) so the glTF exporter writes three animations.

Everything is sampled data: no constraints, drivers or IK left. Quaternions are made hemisphere-continuous.
"""
import os, json
import numpy as np
import bpy
from mathutils import Matrix, Quaternion, Vector
from exp_common import WORK

MODES = ('red', 'blue', 'green')
BOOK_OF = {'green': 'Book2_Moving', 'blue': 'Book1_Code', 'red': 'Book3_Untold'}
EPS_T, EPS_R = 2e-6, 2e-6


def _continuous(q):
    q = np.array(q, float)
    for i in range(1, len(q)):
        if np.dot(q[i], q[i - 1]) < 0:
            q[i] = -q[i]
    return q


def _keys(owner, act, path, idx, frames, values):
    fc = act.fcurve_ensure_for_datablock(owner, path, index=idx)
    n = len(frames)
    fc.keyframe_points.add(n)
    co = np.empty(2 * n, dtype=np.float32)
    co[0::2] = frames; co[1::2] = values
    fc.keyframe_points.foreach_set('co', co)
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'
    fc.update()


def load_clips():
    return {m: json.load(open(os.path.join(WORK, 'clip_%s.json' % m))) for m in MODES}


def moved(arr, eps):
    a = np.asarray(arr, float)
    return float(np.abs(a - a[0]).max()) > eps


def push_track(owner, act, name, start=0):
    ad = owner.animation_data
    tr = ad.nla_tracks.new(); tr.name = name
    st = tr.strips.new(name, start, act)
    st.name = name
    st.extrapolation = 'NOTHING'
    ad.action = None
    return tr


def build(rig, books, clips, log=print):
    """rig: HandRig armature object; books: {name: shell object}. Returns {mode: dict(end, moved books, bones)}."""
    info = {}
    rig.rotation_mode = 'QUATERNION'
    for pb in rig.pose.bones:
        pb.rotation_mode = 'QUATERNION'
    for ob in [rig] + list(books.values()):
        ob.rotation_mode = 'QUATERNION'
        ob.animation_data_clear()
        ob.animation_data_create()
    for mode in MODES:
        d = clips[mode]
        fr = np.array(d['frames'], float) - 1.0     # glTF time 0 = frame 1
        n = len(fr)
        act = bpy.data.actions.new('grab_%s_rig' % mode)
        rig.animation_data.action = act
        # ---- HandRig object: world location / rotation (no parent), scale is constant
        loc = np.array([r[0] for r in d['rig']]); quat = _continuous([r[1] for r in d['rig']])
        for i in range(3):
            _keys(rig, act, 'location', i, fr, loc[:, i])
        for i in range(4):
            _keys(rig, act, 'rotation_quaternion', i, fr, quat[:, i])
        # ---- bones
        nb = 0
        for bn, rows in d['bones'].items():
            bl = np.array([r[0] for r in rows]); bq = _continuous([r[1] for r in rows]); bs = np.array([r[2] for r in rows])
            if moved(bq, EPS_R) or abs(bq[0]).max() > 0 and not np.allclose(bq[0], [1, 0, 0, 0], atol=1e-6):
                for i in range(4):
                    _keys(rig, act, 'pose.bones["%s"].rotation_quaternion' % bn, i, fr, bq[:, i])
                nb += 1
            if moved(bl, EPS_T) or np.abs(bl[0]).max() > 1e-7:
                for i in range(3):
                    _keys(rig, act, 'pose.bones["%s"].location' % bn, i, fr, bl[:, i])
            if moved(bs, 1e-6) or not np.allclose(bs[0], 1.0, atol=1e-6):
                for i in range(3):
                    _keys(rig, act, 'pose.bones["%s"].scale' % bn, i, fr, bs[:, i])
        push_track(rig, act, 'grab_%s' % mode)
        mv = []
        # ---- books: world matrix of the *pages* = the shell at its original origin (red's origin was re-centred in the blue build)
        for bname, ob in books.items():
            rows = d['books'][bname + '_pages']
            bl = np.array([r[0] for r in rows]); bq = _continuous([r[1] for r in rows])
            if not (moved(bl, EPS_T) or moved(bq, EPS_R)):
                continue
            mv.append(bname)
            bact = bpy.data.actions.new('grab_%s_%s' % (mode, bname))
            ob.animation_data.action = bact
            for i in range(3):
                _keys(ob, bact, 'location', i, fr, bl[:, i])
            for i in range(4):
                _keys(ob, bact, 'rotation_quaternion', i, fr, bq[:, i])
            push_track(ob, bact, 'grab_%s' % mode)
        info[mode] = dict(end=int(d['end']), moved=mv, keyed_bones=nb)
        log('ANIM', mode, info[mode])
    # rest pose = frame 1 of the green clip (all clips start with the hand off-screen right and the books in place)
    g = clips['green']
    rig.location = Vector(g['rig'][0][0]); rig.rotation_quaternion = Quaternion(g['rig'][0][1]); rig.scale = Vector(g['rig'][0][2])
    for pb in rig.pose.bones:
        r = g['bones'][pb.name][0]
        pb.location = Vector(r[0]); pb.rotation_quaternion = Quaternion(r[1]); pb.scale = Vector(r[2])
    for bname, ob in books.items():
        r = g['books'][bname + '_pages'][0]
        ob.location = Vector(r[0]); ob.rotation_quaternion = Quaternion(r[1]); ob.scale = Vector(r[2])
    return info
