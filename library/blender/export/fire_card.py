"""FireCard geometry: the crop rectangle of the fire loop (work/fire_crop.json, frame fractions of the 16:9 hero frame) unprojected onto
the plane through the flame centre that faces the camera.  Writes work/fire_card.json (world centre, camera-parallel quaternion, size in m).
  blender -b work/green.blend -P fire_card.py
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *

sc = bpy.context.scene
cam = set_hero_cam(sc)
bpy.context.view_layer.update()
rig = bpy.data.objects['FireRig']
anchor = rig.matrix_world @ Vector((0.0, 0.0, 0.275))          # flame centroid height measured from the sim (fire_light.json centroid z)
crop = json.load(open(os.path.join(WORK, 'fire_crop.json')))
x0, y0, x1, y1 = crop['crop']                                  # y down
M = cam.matrix_world
fwd = (M.to_3x3() @ Vector((0, 0, -1))).normalized()
D = (anchor - M.translation).dot(fwd)
fr = cam.data.view_frame(scene=sc)                             # corners in camera space at z = zf (shift included)
xs = sorted(v.x for v in fr); ys = sorted(v.y for v in fr); zf = fr[0].z
xl, xr, yb, yt = xs[0], xs[-1], ys[0], ys[-1]
k = D / abs(zf)


def pt(u, v_down):
    v = 1.0 - v_down
    return Vector((xl + u * (xr - xl), yb + v * (yt - yb), zf)) * k


a, b = pt(x0, y1), pt(x1, y0)                                  # bottom-left, top-right (camera space, z = -D)
cen_cam = (a + b) / 2
w, h = abs(b.x - a.x), abs(b.y - a.y)
centre = M @ cen_cam
q = M.to_quaternion()
out = dict(center=list(centre), quat=[q.w, q.x, q.y, q.z], size_m=[w, h], depth=D, anchor=list(anchor), loop_px=crop['size'],
           crop_frac=crop['crop'])
json.dump(out, open(os.path.join(WORK, 'fire_card.json'), 'w'), indent=1)
print('FIRECARD', out)
