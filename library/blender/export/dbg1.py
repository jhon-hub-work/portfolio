import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *
sc = bpy.context.scene
cam = set_hero_cam(sc)
bpy.context.view_layer.update()
fr = cam.data.view_frame(scene=sc)
print('DBG frame', [tuple(round(c,3) for c in v) for v in fr])
planes = frustum_planes(sc, cam)
for pt in [(0.1,0,0.1),(0.5,0.1,0.2),(-0.9,2.0,0.0),(-1.0,2.0,-0.2),(1.5,0.3,0.2),(-0.4,0.3,0.3)]:
    p = Vector(pt)
    print('DBG pt', pt, [round((p - q).dot(n),3) for q, n in planes])
