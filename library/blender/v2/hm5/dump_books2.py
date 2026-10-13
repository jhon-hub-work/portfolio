import bpy, numpy as np, json
out = {}
for o in bpy.data.collections['Books'].objects:
    if o.type != 'MESH' or o.name.endswith('_pages'): continue
    mw = np.array(o.matrix_world); me = o.data
    v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3)
    w = v @ mw[:3, :3].T + mw[:3, 3]
    out[o.name] = [w.min(0).tolist(), w.max(0).tolist()]
json.dump(out, open('D:/Work/Claude/portfolio/library/blender/v2/hm5/books_bbox.json', 'w'))
print('BOOKS', len(out))
