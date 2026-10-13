import bpy, sys
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
sc = bpy.context.scene
for ob in list(bpy.data.objects):
    if ob.name.startswith(('Fire_Domain', 'Fire_Flow', 'Fire_Spot', 'Spark_')):
        bpy.data.objects.remove(ob, do_unlink=True)
cam = sc.camera
cd = cam.data
cam.animation_data_clear()
cam.location = (-0.75, -1.0, 0.322)
cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 24.0; cd.lens = 1895.0 / 715.0 * 24.0; cd.shift_y = -244.5 / 715.0
for asp in (16/9, 21/9, 4/3):
    sc.render.resolution_x = int(1000 * asp); sc.render.resolution_y = 1000
    for f in (1, 14, 30):
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        xs = []
        for n in ('Hand', 'Cuff_Sleeve', 'Cuff_Band', 'Nail_index'):
            ob = bpy.data.objects[n].evaluated_get(dg)
            me = ob.to_mesh()
            for v in me.vertices:
                p = world_to_camera_view(sc, cam, ob.matrix_world @ v.co)
                xs.append((p.x, p.y, p.z))
            ob.to_mesh_clear()
        mnx = min(p[0] for p in xs); mxx = max(p[0] for p in xs)
        vis = [p for p in xs if p[2] > 0 and -0.02 < p[0] < 1.02 and -0.02 < p[1] < 1.02]
        print('HANDVIS', bpy.path.basename(bpy.data.filepath), 'asp %.2f' % asp, 'frame', f, 'x range %.2f..%.2f' % (mnx, mxx), 'verts inside frame:', len(vis))
