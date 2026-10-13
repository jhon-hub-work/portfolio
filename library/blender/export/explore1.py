import bpy
import numpy as np
sc = bpy.context.scene
for ob in list(bpy.data.objects):
    if ob.name.startswith(('Fire_Domain', 'Fire_Flow', 'Fire_Spot', 'Spark_')):
        bpy.data.objects.remove(ob, do_unlink=True)
sc.frame_set(1)


def ev(name, disable_arm=False):
    ob = bpy.data.objects[name]
    for m in ob.modifiers:
        if m.type == 'ARMATURE':
            m.show_viewport = not disable_arm
    dg = bpy.context.evaluated_depsgraph_get()
    e = ob.evaluated_get(dg)
    me = e.to_mesh()
    me.calc_loop_triangles()
    r = (len(me.vertices), len(me.polygons), len(me.loop_triangles))
    e.to_mesh_clear()
    return r


for n in ('Book1_Code', 'Book1_Code_pages', 'Far_1', 'Up_0', 'LowFlat_0', 'Bowl', 'Upright_L', 'Back_Planks', 'WallPlank_0',
          'Mantel', 'Hearth', 'FireBack', 'Grate', 'Log1', 'Embers', 'Cuff_Sleeve', 'Cuff_Band', 'Cuff_Flap', 'Nail_index'):
    print('EVAL', n, ev(n))
ob = bpy.data.objects['Hand']
for m in ob.modifiers:
    print('HANDMOD', m.type, m.name, getattr(m, 'levels', None), getattr(m, 'render_levels', None))
ob.modifiers['Subsurf'].levels = 2
print('EVAL Hand lvl2 (arm off)', ev('Hand', True))
print('Hand UV', [u.name for u in ob.data.uv_layers], 'verts', len(ob.data.vertices))
print('view transform', sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure)
print('cycles samples', sc.cycles.samples)
b = bpy.data.objects['Book2_Moving']
prev = None
for f in range(1, 150):
    sc.frame_set(f)
    m = np.array(b.matrix_world)
    if prev is not None and np.abs(m - prev).max() > 1e-9:
        print('GREEN BOOK first moves at frame', f)
        break
    prev = m
for n in ('Book1_Code', 'Book2_Moving', 'Book3_Untold'):
    ob = bpy.data.objects[n]
    print('BOOK', n, [round(v, 3) for v in ob.dimensions], tuple(round(v, 3) for v in ob.location))
