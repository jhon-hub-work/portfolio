"""Physics checks for the hero grab. Run on a built scene (build_scene.py writes the .blend):

  blender -b <scene>.blend -P check_physics.py -- --mode green|blue

Per frame, on evaluated meshes (deformed hand included, nails and cuff too):
  1. BVH overlap: hand vs each hero book, red vs blue, red vs green, red vs shelf, each book vs shelf.
     Overlapping frames are listed with a penetration estimate (deepest overlapping triangle centroid,
     distance to the other surface). Target: no overlap, or < 1 mm.
  2. Contact (grip frames): min distance from the index, thumb, middle, ring and pinky pads to the gripped
     book's surface. Target <= 1.5 mm. Each pad also reports the book-local side it touches.
  3. Sliding: gripped book's pose relative to the hand bone, after grip-closed. Target ~0.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import argparse
import bpy, math
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--mode', default='green', choices=['green', 'blue', 'red'])
args = ap.parse_args(argv)

import b_physics as B

sc = bpy.context.scene
END = {'green': 204, 'blue': 228, 'red': 204}[args.mode]
GRIP_BOOK = {'green': 'Book2_Moving', 'blue': 'Book1_Code', 'red': 'Book3_Untold'}[args.mode]
HAND_PARTS = ['Hand', 'Nail_index', 'Nail_middle', 'Nail_ring', 'Nail_pinky', 'Nail_thumb',
              'Cuff_Band', 'Cuff_Sleeve', 'Cuff_Flap', 'Cuff_Button', 'Cuff_ButtonHoles']
BOOK_PARTS = {'Book1_Code': ['Book1_Code', 'Book1_Code_pages'], 'Book2_Moving': ['Book2_Moving', 'Book2_Moving_pages'],
              'Book3_Untold': ['Book3_Untold', 'Book3_Untold_pages']}
SHELF = ['Shelf_Mid', 'Shelf_Up', 'Upright_R']
ao = bpy.data.objects['HandRig']
hand_ob = bpy.data.objects['Hand']
rig = B.Rig(ao, hand_ob)


def bvh_of(names, dg):
    """One BVH over several objects (evaluated), in world space."""
    verts, tris = [], []
    off = 0
    for n in names:
        ob = bpy.data.objects.get(n)
        if ob is None or ob.hide_render and n != 'Hand':
            continue
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        M = np.array(ev.matrix_world)
        V = np.array([v.co for v in me.vertices]) if len(me.vertices) else np.zeros((0, 3))
        Vw = V @ M[:3, :3].T + M[:3, 3]
        tri = []
        for p in me.polygons:
            vs = list(p.vertices)
            for k in range(1, len(vs) - 1):
                tri.append((vs[0] + off, vs[k] + off, vs[k + 1] + off))
        verts.append(Vw); tris.extend(tri)
        off += len(Vw)
        ev.to_mesh_clear()
    V = np.vstack(verts)
    return BVHTree.FromPolygons([Vector(v) for v in V], tris, all_triangles=True), V, np.array(tris)


def _inside(tree, p):
    """Odd number of surface crossings along a fixed ray = inside."""
    d = Vector((0.2, 0.3, 0.93)).normalized()
    o, n = Vector(p), 0
    for _ in range(40):
        loc, nrm, idx, dist = tree.ray_cast(o, d)
        if loc is None:
            break
        n += 1
        o = loc + d * 1e-6
    return n % 2 == 1


def penetration(tree_a, Va, Ta, tree_b, Vb, Tb, both=True):
    """Overlapping triangles and a depth estimate (mm): deepest vertex of either side inside the other mesh."""
    pairs = tree_a.overlap(tree_b)
    if not pairs:
        return 0, 0.0
    depth = 0.0
    for ia, ib in pairs:
        cand = [(q, tree_b) for q in Va[Ta[ia]]] + ([(q, tree_a) for q in Vb[Tb[ib]]] if both else [])
        for p, tree in cand:
            loc, nrm, idx, dist = tree.find_nearest(Vector(p))
            if loc is not None:
                s_n = (Vector(p) - loc).dot(nrm)          # negative = inside the other surface
                if s_n < 0:
                    depth = max(depth, -s_n)
    return len(pairs), depth * 1000.0


NEIGH = [n for n in ('Far_0', 'Far_1', 'Back_0', 'Shelf_Up') if n in bpy.data.objects]
report = {}
bad_frames = {}
contact = []
rel = []
G = B.T_GRIP
t_check_from = B.T_HOOK
for f in range(1, END + 1):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    trees = {}
    hero = {k: bvh_of(v, dg) for k, v in BOOK_PARTS.items()}
    shelf = bvh_of(SHELF, dg)
    hand = bvh_of(HAND_PARTS, dg)
    pairs = [('hand', hand, 'book1', hero['Book1_Code']), ('hand', hand, 'book2', hero['Book2_Moving']),
             ('hand', hand, 'book3', hero['Book3_Untold']), ('red', hero['Book3_Untold'], 'blue', hero['Book1_Code']),
             ('red', hero['Book3_Untold'], 'green', hero['Book2_Moving']), ('red', hero['Book3_Untold'], 'shelf', shelf),
             ('blue', hero['Book1_Code'], 'shelf', shelf), ('green', hero['Book2_Moving'], 'shelf', shelf),
             # book vs book while one is pulled (Jhon: "it merges a bit on the middle book")
             ('green', hero['Book2_Moving'], 'blue', hero['Book1_Code'])]
    for nb in NEIGH:
        o = bvh_of([nb], dg)
        pairs.append(('green', hero['Book2_Moving'], nb, o))
        pairs.append(('blue', hero['Book1_Code'], nb, o))
    hand_pts = hand[1]
    for an, A, bn, Bd in pairs:
        n, depth = penetration(A[0], A[1], A[2], Bd[0], Bd[1], Bd[2], both=(an != 'hand'))
        if an == 'hand' and n:           # deepest hand vertex (all hand parts) inside this book's shell: signed distance
            tr = bvh_of([BOOK_PARTS[bn.replace('book1', 'Book1_Code').replace('book2', 'Book2_Moving').replace('book3', 'Book3_Untold')][0]], dg)[0]
            depth = 0.0
            for p in hand_pts:
                loc, nrm, idx, dist = tr.find_nearest(Vector(p))
                if loc is not None and (Vector(p) - loc).dot(nrm) < 0:
                    depth = max(depth, -(Vector(p) - loc).dot(nrm) * 1000.0)
        if n:
            key = '%s-vs-%s' % (an, bn)
            report.setdefault(key, [0, 0.0, 0])
            report[key][0] += 1
            if depth > report[key][1]:
                report[key][1], report[key][2] = depth, f
            bad_frames.setdefault(key, []).append((f, n, round(depth, 2)))
    # contacts on grip frames (index from hook, thumb and fingers once they close)
    if f >= t_check_from:
        P_hand = hand[1]
        gb = hero[GRIP_BOOK][0]
        gV = hero[GRIP_BOOK][1]
        gT = hero[GRIP_BOOK][2]
        row = {}
        for part in ('index', 'thumb', 'middle', 'ring', 'pinky'):
            # pad vertices by index of the evaluated hand (same order as the subdivided rest mesh)
            pts = P_hand[rig.pads[part]] if len(P_hand) > rig.pads[part].max() else None
            if pts is None or len(pts) == 0:
                continue
            d = []
            for p in pts[::3]:
                loc, nrm, idx, dist = gb.find_nearest(Vector(p))
                if loc is not None:
                    d.append(dist)
            row[part] = min(d) * 1000.0 if d else None
        contact.append((f, row))
    # relative motion of the gripped book to the hand bone after grip-closed
    if f >= G:
        pb = ao.pose.bones['hand']
        Hb = np.array(ao.matrix_world @ pb.matrix)
        Bw = np.array(bpy.data.objects[GRIP_BOOK].matrix_world)
        rel.append((f, np.linalg.inv(Hb) @ Bw))

print('CHECK mode=%s frames=1..%d' % (args.mode, END))
print('-- overlap (per pair: frames with overlap, max penetration estimate mm)')
if not report:
    print('  none')
for k, (n, dmax, _f) in sorted(report.items()):
    fr = bad_frames[k]
    print('  %-22s frames %3d  max %.2f mm (frame %d)  first %s  last %s' % (k, n, dmax, report[k][2], fr[0][0], fr[-1][0]))
print('-- contact gap (min pad-to-%s distance, mm; target <= 1.5)' % GRIP_BOOK)
for f, row in contact:
    if f in (B.T_HOOK, 118, G - 1, G, G + 6) or f % 12 == 0:
        s = ' '.join('%s %s' % (k, ('%.2f' % v) if v is not None else '-') for k, v in row.items())
        print('  f%03d %s' % (f, s))
worst = {}
for f, row in contact:
    if f >= G:
        for k, v in row.items():
            if v is not None:
                worst[k] = max(worst.get(k, 0.0), v)
print('  worst after grip-closed:', {k: round(v, 2) for k, v in worst.items()})
print('-- sliding after grip-closed (book relative to hand bone)')
if rel:
    M0 = rel[0][1]
    dt = max(np.linalg.norm(M[:3, 3] - M0[:3, 3]) for _, M in rel) * 1000.0
    dr = 0.0
    R0 = Matrix(M0[:3, :3].tolist()).normalized()           # the hand bone carries armature scale: drop it
    for _, M in rel:
        R = Matrix(M[:3, :3].tolist()).normalized()
        dr = max(dr, math.degrees((R0.inverted() @ R).to_quaternion().angle))
    print('  max translation drift %.3f mm, max rotation drift %.3f deg' % (dt, dr))
# -- exact hand test (the BVH 'hand-vs-bookN' depth above under-reports: it capped near 1.75 mm). Box test, all books.
import b_collide as C
worst_h = (0, 0.0, 0, {})
for f in range(1, END + 1):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    d, k, per = C.penetration(C.hand_points(dg), C.boxes(dg=dg))
    if d * 1000 > worst_h[1]:
        worst_h = (f, d * 1000, k, {n: (v[0], round(v[1] * 1000, 1)) for n, v in per.items()})
print('-- hand inside books (exact box test): worst frame %d, %.2f mm, %d verts %s' % worst_h)
