import bpy, sys, numpy as np, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE = 'D:/Work/Claude/portfolio/library/blender/v2/hm5/'
dg = bpy.context.evaluated_depsgraph_get()
trees = []
for o in bpy.data.collections['Books'].objects:
    if o.type != 'MESH': continue
    me = o.data
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(o.matrix_world); bm.verts.ensure_lookup_table()
    trees.append((o.name, BVHTree.FromBMesh(bm)))
frs = sys.argv[sys.argv.index('--') + 1:]
names = ['th', 'in', 'mi', 'ri', 'pi']
for fr in frs:
    d = np.load(HERE + 'hv_%02d.npz' % int(fr)); X, T = d['X'], d['tips']
    def depth(v):   # signed: >0 inside (mm), <0 outside distance to nearest book surface
        best = None
        for n, t in trees:
            loc, nor, idx, dist = t.find_nearest(Vector(v), 0.05)
            if loc is None: continue
            s = (Vector(v) - loc).dot(nor)
            sd = -dist if s >= 0 else dist
            if best is None or abs(sd) < abs(best[0]): best = (sd, n)
        return best
    ins = [(depth(v), i) for i, v in enumerate(X)]
    ins = [(b, i) for b, i in ins]
    deep = sorted([(b[0], b[1], tuple(np.round(X[i]*1000).astype(int))) for b, i in ins if b and b[0] > 0], reverse=True)
    print('COL f%s verts inside a book: %d, deepest %s mm' % (fr, len(deep), round(deep[0][0] * 1000, 1) if deep else 0))
    for dd in deep[:4]: print('COL    deep', round(dd[0]*1000,1), dd[1], dd[2])
    for k, nm in enumerate(names):
        b = depth(T[k]); print('COL   tip', nm, 'signed dist mm (+inside)', None if not b else round(b[0] * 1000, 1), b[1] if b else '')
