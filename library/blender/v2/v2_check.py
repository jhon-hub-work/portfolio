"""V2 collision / physics check for one grab blend (library_v2_<mode>.blend).

  blender -b library_v2_green.blend -P v2_check.py -- --mode green|blue|red [--putback] [--step 1] [--json out.json]

Per frame (evaluated meshes: deformed hand + nails + cuff + sleeve, books with their live bevel/solidify):
  1. HAND vs EVERY book and shelf part, exact box test (v2_collide.penetration): deepest hand vertex inside a box, mm.
     The boxes are the books' / planks' bounding boxes, a little larger than the real (rounded) spines, so this is
     conservative: real surface penetration is <= this number.
  2. BOOK vs BOOK / SHELF, real evaluated meshes (BVH triangle overlap): hero vs hero, hero vs every filler book, plank, upright.
     Overlapping frames are listed with a depth estimate (deepest vertex of one mesh inside the other).
  3. Contact gap of the five pads to the gripped book after the grip frame, and sliding of the book relative to the hand bone.
--putback checks the exact frames of the put-back clip (END -> 78 then 56 -> 1 at 2.5x, fractional frames included)."""
import sys, os, math, argparse, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import bpy
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--mode', default='green', choices=['green', 'blue', 'red'])
ap.add_argument('--putback', action='store_true')
ap.add_argument('--step', type=float, default=1.0)
ap.add_argument('--json', default='')
args = ap.parse_args(argv)

import v2_physics as B
import v2_collide as C
import v2_anim as A

sc = bpy.context.scene
END = A.F_END[args.mode]
GRIP_BOOK = {'green': 'Book2_Moving', 'blue': 'Book1_Code', 'red': 'Book3_Untold'}[args.mode]
HEROES = {'Book1_Code': ['Book1_Code', 'Book1_Code_pages'], 'Book2_Moving': ['Book2_Moving', 'Book2_Moving_pages'],
          'Book3_Untold': ['Book3_Untold', 'Book3_Untold_pages']}
ao = bpy.data.objects['HandRig']
rig = B.Rig(ao, bpy.data.objects['Hand'])


def frames_list():
    if not args.putback:
        n = int(round((END - 1) / args.step))
        return [1 + i * args.step for i in range(n + 1)]
    out, f = [], float(END)
    while f >= 78 - 1e-6:
        out.append(f); f -= 2.5 * args.step
    f = 56.0
    while f >= 1 - 1e-6:
        out.append(f); f -= 2.5 * args.step
    return out


def set_frame(f):
    sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f))


def bvh_of(names, dg):
    """One world-space BVH over several objects (evaluated). Returns (tree, V, T)."""
    verts, tris, off = [], [], 0
    for n in names:
        ob = bpy.data.objects.get(n)
        if ob is None:
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        M = np.array(ev.matrix_world)
        Vw = co @ M[:3, :3].T + M[:3, 3]
        me.calc_loop_triangles()
        tr = np.empty(len(me.loop_triangles) * 3, dtype=np.int64); me.loop_triangles.foreach_get('vertices', tr)
        tris.append(tr.reshape(-1, 3) + off); verts.append(Vw); off += len(Vw)
        ev.to_mesh_clear()
    V = np.vstack(verts); T = np.vstack(tris)
    return BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True), V, T


def depth_of(tree_a, Va, Ta, tree_b, Vb, Tb):
    """Overlapping triangle pairs and the deepest vertex of either mesh inside the other (mm)."""
    pairs = tree_a.overlap(tree_b)
    if not pairs:
        return 0, 0.0
    ia = sorted({p[0] for p in pairs}); ib = sorted({p[1] for p in pairs})
    depth = 0.0
    for idx in np.unique(Ta[ia]):
        loc, nrm, _, _ = tree_b.find_nearest(Vector(Va[idx]))
        if loc is not None:
            s = (Vector(Va[idx]) - loc).dot(nrm)
            if s < 0: depth = max(depth, -s)
    for idx in np.unique(Tb[ib]):
        loc, nrm, _, _ = tree_a.find_nearest(Vector(Vb[idx]))
        if loc is not None:
            s = (Vector(Vb[idx]) - loc).dot(nrm)
            if s < 0: depth = max(depth, -s)
    return len(pairs), depth * 1000.0


# static scenery (never moves): fillers + shelf parts
dg0 = bpy.context.evaluated_depsgraph_get()
STATIC = [n for n in C.neigh_names() if n != 'Back' and bpy.data.objects.get(n) is not None]
static_trees = {n: bvh_of([n] + [c.name for c in bpy.data.objects[n].children], dg0) for n in STATIC}
print('static objects', len(static_trees))

worst_hand = (0.0, None, 0, {})
overlaps = {}
contact, rel = [], []
frames = frames_list()
G = B.T_GRIP
for f in frames:
    set_frame(f)
    dg = bpy.context.evaluated_depsgraph_get()
    # 1. hand vs boxes
    d, k, per = C.penetration(C.hand_points(dg), C.boxes(dg=dg))
    if d * 1000 > worst_hand[0]:
        worst_hand = (d * 1000, f, k, {n: (v[0], round(v[1] * 1000, 2)) for n, v in per.items()})
    # 2. books
    hero = {n: bvh_of(v, dg) for n, v in HEROES.items()}
    names = list(HEROES)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            n_, dp = depth_of(*hero[a], *hero[b])
            if n_:
                key = '%s-vs-%s' % (a, b); o = overlaps.setdefault(key, [0, 0.0, f]); o[0] += 1
                if dp > o[1]: o[1], o[2] = dp, f
        for s, st in static_trees.items():
            n_, dp = depth_of(*hero[a], *st)
            if n_:
                key = '%s-vs-%s' % (a, s); o = overlaps.setdefault(key, [0, 0.0, f]); o[0] += 1
                if dp > o[1]: o[1], o[2] = dp, f
    # 3. contacts (grabs only, from the hook)
    if not args.putback and f >= B.T_HOOK:
        ev = bpy.data.objects['Hand'].evaluated_get(dg); me = ev.to_mesh()
        P = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', P); P = P.reshape(-1, 3)
        Mw = np.array(ev.matrix_world); P = P @ Mw[:3, :3].T + Mw[:3, 3]; ev.to_mesh_clear()
        tr = hero[GRIP_BOOK][0]
        row = {}
        for part in B.PARTS:
            pts = P[rig.pads[part]]
            dd = [tr.find_nearest(Vector(p))[3] for p in pts[::3]]
            row[part] = min(dd) * 1000.0 if dd else None
        contact.append((f, row))
    if not args.putback and f >= G:
        pb = ao.pose.bones['hand']
        Hb = np.array(ao.matrix_world @ pb.matrix)
        Bw = np.array(bpy.data.objects[GRIP_BOOK].matrix_world)
        rel.append((f, np.linalg.inv(Hb) @ Bw))

print('CHECK mode=%s %s frames=%d (%.1f..%.1f)' % (args.mode, 'PUTBACK' if args.putback else 'GRAB', len(frames), min(frames), max(frames)))
print('HAND vs boxes (exact, conservative): worst %.2f mm at frame %s, %d verts %s' % worst_hand)
print('BOOK overlaps (real meshes):')
if not overlaps:
    print('  none')
for k, (n, dp, f) in sorted(overlaps.items()):
    print('  %-34s frames %3d  max depth %.2f mm (frame %s)' % (k, n, dp, f))
res = dict(mode=args.mode, putback=args.putback, hand_worst_mm=round(worst_hand[0], 3), hand_worst_frame=worst_hand[1],
           overlaps={k: [v[0], round(v[1], 3), v[2]] for k, v in overlaps.items()})
if contact:
    print('contact gap, pad to %s (mm; target <= 1.5):' % GRIP_BOOK)
    for f, row in contact:
        if f in (B.T_HOOK, 118, G - 1, G, G + 6) or int(f) % 16 == 0:
            print('  f%03d %s' % (f, ' '.join('%s %s' % (k, ('%.2f' % v) if v is not None else '-') for k, v in row.items())))
    worst = {}
    for f, row in contact:
        if f >= G:
            for k, v in row.items():
                if v is not None: worst[k] = max(worst.get(k, 0.0), v)
    print('  worst after grip-closed:', {k: round(v, 2) for k, v in worst.items()})
    res['contact_after_grip'] = {k: round(v, 2) for k, v in worst.items()}
if rel:
    M0 = rel[0][1]
    dt = max(np.linalg.norm(M[:3, 3] - M0[:3, 3]) for _, M in rel) * 1000.0
    R0 = Matrix(M0[:3, :3].tolist()).normalized(); dr = 0.0
    for _, M in rel:
        dr = max(dr, math.degrees((R0.inverted() @ Matrix(M[:3, :3].tolist()).normalized()).to_quaternion().angle))
    print('sliding after grip-closed: max translation drift %.3f mm, max rotation drift %.3f deg' % (dt, dr))
    res['slide_mm'] = round(dt, 3); res['slide_deg'] = round(dr, 3)
if args.json:
    json.dump(res, open(args.json, 'w'), indent=1)
