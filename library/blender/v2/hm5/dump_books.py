import bpy, numpy as np, sys
out = []
for o in bpy.data.objects:
    if o.type != 'MESH': continue
    mw = np.array(o.matrix_world)
    me = o.data
    if len(me.vertices) == 0: continue
    v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
    w = v @ mw[:3, :3].T + mw[:3, 3]
    out.append((o.name, w.min(0), w.max(0), len(v), tuple(c.name for c in o.users_collection)))
for n, a, b, k, c in sorted(out, key=lambda t: t[1][0]):
    print('OBJ', n, np.round(a, 3).tolist(), np.round(b, 3).tolist(), k, c)
