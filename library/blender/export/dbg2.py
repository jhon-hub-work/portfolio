import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *
sc = bpy.context.scene
drop_fire_sim()
cam = set_hero_cam(sc)
bpy.context.view_layer.update()
planes = frustum_planes(sc, cam)
for nm in ('Hearth', 'Upright_L', 'Back_Planks', 'WallPlank_2', 'Shelf_Mid'):
    src = bpy.data.objects[nm]
    cp = evaluated_copy(src, nm + '_t', disable_armature=False)
    print('DBG', nm, 'start faces', len(cp.data.polygons), 'loc', tuple(round(c,2) for c in cp.matrix_world.translation))
    mw = cp.matrix_world
    xs = [mw @ v.co for v in cp.data.vertices]
    print('DBG   world bbox', [round(min(p[i] for p in xs),2) for i in range(3)], [round(max(p[i] for p in xs),2) for i in range(3)])
    for k, (p, n) in enumerate(planes):
        crop_to_frustum(cp, [(p, n)])
        print('DBG   after plane', k, len(cp.data.polygons))
    nb = cull_backfaces(cp, cam.location, thr=0.25)
    print('DBG   culled', nb, 'left', len(cp.data.polygons))
