"""Poster stills from the real Cycles scene (real Mantaflow fire), scene at rest (hand hidden / off-screen), + book hotspots.

  blender -b work/green.blend -P poster_render.py -- --mode wide|portrait [--samples 700] [--frame 94] [--scale 1.0] [--noreder]
Writes work/poster_<mode>.png (16 bit) and work/hotspots_<mode>.json (normalised 0..1 boxes, y down).
"""
import sys, os, math, json, argparse, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--mode', default='wide')
ap.add_argument('--samples', type=int, default=700)
ap.add_argument('--frame', type=int, default=94)
ap.add_argument('--scale', type=float, default=1.0)
ap.add_argument('--norender', action='store_true')
ap.add_argument('--tag', default='')
ap.add_argument('--raw', action='store_true')
ap.add_argument('--nofire', action='store_true')
a = ap.parse_args(argv)

sc = bpy.context.scene
sc.frame_set(a.frame)
for n in ['HandRig'] + HAND_PARTS:
    ob = bpy.data.objects.get(n)
    if ob:
        ob.hide_render = True; ob.hide_viewport = True
if a.nofire:      # projection source for the baked env: lights + glowing logs stay, flames / smoke / sparks are left to the fire card
    for ob in bpy.data.objects:
        if ob.name.startswith(FIRE_PREFIX):
            ob.hide_render = True
cam = set_hero_cam(sc, wide=True)
cd = cam.data
if a.mode == 'portrait':
    set_portrait_cam(cam)
    res = (900, 1600)
else:
    res = (1600, 900)
bpy.context.view_layer.update()

# hotspots: boxes of the three books (shell + pages) at rest
hot = {}
dg = bpy.context.evaluated_depsgraph_get()
sc.render.resolution_x, sc.render.resolution_y = res
for n in BOOKS:
    xs, ys = [], []
    for nm in (n, n + '_pages'):
        ob = bpy.data.objects[nm].evaluated_get(dg)
        me = ob.to_mesh()
        for v in me.vertices:
            p = world_to_camera_view(sc, cam, ob.matrix_world @ v.co)
            xs.append(p.x); ys.append(1.0 - p.y)
        ob.to_mesh_clear()
    hot[n] = dict(x0=round(min(xs), 4), y0=round(min(ys), 4), x1=round(max(xs), 4), y1=round(max(ys), 4))
print('POSTER hotspots', a.mode, hot)
json.dump(dict(mode=a.mode, frame=a.frame, size=list(res), boxes=hot,
               camera=dict(lens=cd.lens, sensor_fit=cd.sensor_fit, sensor_width=cd.sensor_width, sensor_height=cd.sensor_height,
                           shift_x=cd.shift_x, shift_y=cd.shift_y, location=list(cam.location),
                           rotation_euler=list(cam.rotation_euler))),
          open(os.path.join(WORK, 'hotspots_%s%s.json' % (a.mode, a.tag)), 'w'))
if a.norender:
    sys.exit(0)

r = sc.render
sc.render.resolution_x, sc.render.resolution_y = int(res[0] * a.scale), int(res[1] * a.scale)
r.resolution_percentage = 100
r.engine = 'CYCLES'
cy = sc.cycles
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.refresh_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')
cy.device = 'GPU'
cy.samples = a.samples
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.008
cy.use_denoising = True
cy.denoiser = 'OPENIMAGEDENOISE'
cy.denoising_input_passes = 'RGB'
cy.denoising_prefilter = 'ACCURATE'
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'; r.image_settings.color_depth = '16'
if a.raw:
    sc.view_settings.view_transform = 'Raw'; sc.view_settings.look = 'None'; sc.view_settings.exposure = 0.0
    r.image_settings.file_format = 'OPEN_EXR'; r.image_settings.color_depth = '32'
    r.filepath = os.path.join(WORK, 'poster_%s%s.exr' % (a.mode, a.tag))
else:
    r.filepath = os.path.join(WORK, 'poster_%s%s.png' % (a.mode, a.tag))
t0 = time.time()
bpy.ops.render.render(write_still=True)
print('POSTER rendered', r.filepath, '%.0fs' % (time.time() - t0), (r.resolution_x, r.resolution_y), 'spp', a.samples)
