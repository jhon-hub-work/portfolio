"""Fire loop: renders the real Mantaflow fire ALONE (everything else hidden, black world) from the hero camera, cropped to the flames.

  blender -b work/green.blend -P fire_loop_render.py -- --probe                  # find the flame box in the hero view -> work/fire_box.json
  blender -b work/green.blend -P fire_loop_render.py -- --render [--f0 64 --n 84 --x 12 --height 512 --samples 128]
Frames go to work/fire_frames/f%04d.png (source frames f0 .. f0+n+x-1); fire_loop_make.py crossfades them into the loop.
Run from work/ (Mantaflow drops waveletNoiseTile.bin in the cwd).
"""
import sys, os, math, json, argparse, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--probe', action='store_true')
ap.add_argument('--render', action='store_true')
ap.add_argument('--f0', type=int, default=64)
ap.add_argument('--n', type=int, default=84)
ap.add_argument('--x', type=int, default=12)
ap.add_argument('--height', type=int, default=512)
ap.add_argument('--samples', type=int, default=128)
ap.add_argument('--margin', type=float, default=0.05)
ap.add_argument('--only', default='')          # comma list of frames (resume)
a = ap.parse_args(argv)

sc = bpy.context.scene
cam = set_hero_cam(sc)
cd = cam.data
# hide everything except the fire domain; no lights, black world
keep = {'Fire_Domain', 'Camera'}
for ob in bpy.data.objects:
    if ob.name not in keep:
        ob.hide_render = True
        ob.hide_viewport = True
sc.world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.0
r = sc.render
r.engine = 'CYCLES'
cy = sc.cycles
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.refresh_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')
cy.device = 'GPU'
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.01
cy.use_denoising = True
cy.denoiser = 'OPENIMAGEDENOISE'
cy.denoising_input_passes = 'RGB'
r.film_transparent = False
r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'; r.image_settings.color_depth = '8'
r.use_border = False

if a.probe:
    r.resolution_x, r.resolution_y = 960, 540
    cy.samples = 24
    import numpy as np
    box = [1.0, 1.0, 0.0, 0.0]
    for f in range(a.f0, a.f0 + a.n + a.x, 8):
        sc.frame_set(f)
        r.filepath = os.path.join(WORK, 'fire_probe_%d.png' % f)
        bpy.ops.render.render(write_still=True)
        bim = bpy.data.images.load(r.filepath, check_existing=False)
        px = np.array(bim.pixels[:], dtype=np.float32).reshape(bim.size[1], bim.size[0], 4)[::-1]      # top row first
        im = px[..., :3].mean(axis=2)
        bpy.data.images.remove(bim)
        ys, xs = np.where(im > 0.06)
        if len(xs):
            box = [min(box[0], xs.min() / 960), min(box[1], ys.min() / 540), max(box[2], xs.max() / 960), max(box[3], ys.max() / 540)]
        print('FIREPROBE frame', f, 'bright px', len(xs), 'box so far', [round(v, 3) for v in box])
    json.dump(dict(x0=box[0], y0=box[1], x1=box[2], y1=box[3]), open(os.path.join(WORK, 'fire_box.json'), 'w'))
    sys.exit(0)

box = json.load(open(os.path.join(WORK, 'fire_box.json')))
m = a.margin
# crop rectangle (frame fractions, y down) padded; keep a fixed aspect from the box
x0, x1 = max(0.0, box['x0'] - m * (box['x1'] - box['x0'])), min(1.0, box['x1'] + m * (box['x1'] - box['x0']))
y0, y1 = max(0.0, box['y0'] - m * (box['y1'] - box['y0'])), min(1.0, box['y1'] + m * (box['y1'] - box['y0']))
base_h = a.height / (y1 - y0)                    # full-frame height such that the crop is `height` px tall
base_w = base_h * 16 / 9
r.resolution_x, r.resolution_y = int(round(base_w)), int(round(base_h))
r.resolution_percentage = 100
r.use_border = True; r.use_crop_to_border = True
r.border_min_x, r.border_max_x = x0, x1
r.border_min_y, r.border_max_y = 1.0 - y1, 1.0 - y0          # border origin is bottom-left
cy.samples = a.samples
w_px = int(round((x1 - x0) * base_w)); h_px = int(round((y1 - y0) * base_h))
print('FIRELOOP crop frac x %.3f-%.3f y %.3f-%.3f -> %dx%d px (full frame %dx%d)' % (x0, x1, y0, y1, w_px, h_px, r.resolution_x, r.resolution_y))
json.dump(dict(crop=[x0, y0, x1, y1], size=[w_px, h_px], full=[r.resolution_x, r.resolution_y], f0=a.f0, n=a.n, x=a.x),
          open(os.path.join(WORK, 'fire_crop.json'), 'w'))
os.makedirs(os.path.join(WORK, 'fire_frames'), exist_ok=True)
frames = [int(v) for v in a.only.split(',')] if a.only else list(range(a.f0, a.f0 + a.n + a.x))
t0 = time.time()
for f in frames:
    fp = os.path.join(WORK, 'fire_frames', 'f%04d.png' % f)
    if os.path.exists(fp) and not a.only:
        continue                                             # resume support
    sc.frame_set(f)
    r.filepath = fp
    bpy.ops.render.render(write_still=True)
    print('FIRELOOP frame', f, '%.0fs elapsed' % (time.time() - t0))
