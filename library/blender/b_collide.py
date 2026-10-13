"""Exact hand-vs-books collision for the grab animations.

Books and shelf parts are boxes in their own frames (bound_box of the evaluated object), so 'inside' is exact and fast
(numpy). The hand is the evaluated Hand mesh plus the nails. Used by b_physics.grip_search_box (grip pose) and
resolve() (every animated frame before grip): it nudges the wrist and opens the non-index fingers just enough that no
hand vertex is inside any book, then the caller smooths the curves.
check: blender -b scene.blend -P b_collide.py -- <mode>   prints per-frame penetration for the scene as built.
"""
import bpy, math
import numpy as np
from mathutils import Vector, Euler

HERO = ('Book1_Code', 'Book2_Moving', 'Book3_Untold')
NEIGH = ('Far_0', 'Far_1', 'Back_0', 'Shelf_Up', 'Shelf_Mid', 'Upright_L')   # shelf parts are single boxes too
MARGIN = 0.0005            # a vertex counts as inside if deeper than 0.5 mm
OPEN_BONES = ('thumb.01', 'thumb.02', 'thumb.03', 'middle.01', 'middle.02', 'middle.03',
              'ring.01', 'ring.02', 'ring.03', 'pinky.01', 'pinky.02', 'pinky.03')


def hand_objects():
    return [o for o in bpy.data.objects if o.name == 'Hand' or o.name.startswith('Nail_')]


def hand_points(dg=None):
    dg = dg or bpy.context.evaluated_depsgraph_get()
    out = []
    for o in hand_objects():
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        M = np.array(ev.matrix_world); ev.to_mesh_clear()
        out.append(co @ M[:3, :3].T + M[:3, 3])
    return np.vstack(out)


def boxes(names=HERO + NEIGH, dg=None):
    dg = dg or bpy.context.evaluated_depsgraph_get()
    out = []
    for n in names:
        o = bpy.data.objects.get(n)
        if o is None:
            continue
        ev = o.evaluated_get(dg)
        bb = np.array([list(c) for c in o.bound_box])
        out.append((n, np.array(ev.matrix_world.inverted()), bb.min(0), bb.max(0)))
    return out


def penetration(P, bxs):
    """Deepest penetration (m) and inside-vertex count over all boxes, plus per-box detail."""
    deep, cnt, per = 0.0, 0, {}
    for n, Mi, lo, hi in bxs:
        Q = P @ Mi[:3, :3].T + Mi[:3, 3]
        d = np.minimum(Q - lo, hi - Q).min(1)
        ins = d > MARGIN
        if ins.any():
            k = int(ins.sum()); dm = float(d[ins].max())
            per[n] = (k, dm); cnt += k; deep = max(deep, dm)
    return deep, cnt, per


def resolve(ao, frames, base_open, index_target=None, w_pen=60.0):
    """Per frame: wrist offset d (3) + finger opening o (0..1, toward base_open) minimising penetration plus small
    deviation. index_target(f) -> (world point, pad idx array) keeps the index pad on its target where given.
    Keys the result on the frame. Returns a list of (f, deep_mm, count) after solving."""
    sc = bpy.context.scene
    report = []
    prev = np.zeros(4)
    for f in frames:
        sc.frame_set(f)
        bpy.context.view_layer.update()
        L = np.array(ao.location)
        rot0 = {bn: tuple(ao.pose.bones[bn].rotation_euler) for bn in OPEN_BONES}
        bxs = boxes()
        tgt = index_target(f) if index_target else None

        def apply(x):
            ao.location = Vector(L + x[:3])
            o = min(1.0, max(0.0, x[3]))
            for bn in OPEN_BONES:
                a, b = rot0[bn], base_open[bn]
                ao.pose.bones[bn].rotation_euler = Euler(tuple(a[i] * (1 - o) + b[i] * o for i in range(3)), 'XYZ')
            bpy.context.view_layer.update()

        def cost(x):
            apply(x)
            P = hand_points()
            deep, cnt, _ = penetration(P, bxs)
            c = w_pen * (deep * 1000) ** 2 + 0.5 * cnt
            c += 0.05 * (np.linalg.norm(x[:3]) * 1000) ** 2 + 20 * x[3] ** 2
            c += 0.02 * (np.linalg.norm(x - prev) * 1000) ** 2 if f != frames[0] else 0.0   # temporal coherence
            if tgt is not None:
                pt, idx = tgt
                c += 0.5 * (np.linalg.norm(P[idx].mean(0) - pt) * 1000) ** 2
            return c, deep, cnt

        x = prev.copy()
        best, deep, cnt = cost(x)
        if deep > 0 or np.any(prev):
            steps = np.array([0.006, 0.006, 0.006, 0.25]); n = 0
            while n < 160 and steps.max() > 0.0006:
                imp = False
                for i in range(4):
                    for sg in (1, -1):
                        y = x.copy(); y[i] += sg * steps[i]
                        if i == 3: y[3] = min(1.0, max(0.0, y[3]))
                        c, d, k = cost(y); n += 1
                        if c < best:
                            best, x, deep, cnt = c, y, d, k; imp = True
                if not imp:
                    steps *= 0.5
        apply(x)
        ao.keyframe_insert('location', frame=f)
        for bn in OPEN_BONES:
            ao.pose.bones[bn].keyframe_insert('rotation_euler', frame=f)
        prev = x
        report.append((f, round(deep * 1000, 2), cnt))
    return report


if __name__ == '__main__':
    import sys
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else ['green']
    sc = bpy.context.scene
    worst = (0, 0.0, 0)
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        deep, cnt, per = penetration(hand_points(dg), boxes(dg=dg))
        if cnt:
            print('f%03d hand inside: %s' % (f, {k: (v[0], round(v[1] * 1000, 1)) for k, v in per.items()}))
        if deep * 1000 > worst[1]:
            worst = (f, deep * 1000, cnt)
    print('HAND-BOOK WORST frame %d deep %.2f mm verts %d' % worst)
