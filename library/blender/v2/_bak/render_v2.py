"""Render from library_v2.blend:  blender -b library_v2.blend -P render_v2.py -- --res 1920x1080 --samples 256 --out x.png [--frames 1-120 --outdir dir]
Frame sequences are resumable: existing frames are skipped (use_overwrite False)."""
import sys, os, time, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy
import v2_render
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--res', default='1920x1080'); ap.add_argument('--samples', type=int, default=256)
ap.add_argument('--thresh', type=float, default=0.01)
ap.add_argument('--out', default=''); ap.add_argument('--frame', type=int, default=1)
ap.add_argument('--frames', default=''); ap.add_argument('--outdir', default='')
ap.add_argument('--exposure', type=float, default=0.0)
ap.add_argument('--depth16', type=int, default=1)
a = ap.parse_args(argv)
sc = bpy.context.scene
w, h = (int(v) for v in a.res.split('x'))
v2_render.setup_render(sc, w, h, a.samples, thresh=a.thresh, exposure=a.exposure, depth16=bool(a.depth16))
t0 = time.time()
if a.frames:
    f0, f1 = (int(v) for v in a.frames.split('-'))
    sc.frame_start, sc.frame_end = f0, f1
    os.makedirs(a.outdir, exist_ok=True)
    sc.render.filepath = os.path.join(a.outdir, 'f_')
    sc.render.use_overwrite = False
    sc.render.use_placeholder = True
    bpy.ops.render.render(animation=True)
    print('ANIM %d-%d took %.1fs' % (f0, f1, time.time() - t0))
else:
    sc.frame_set(a.frame)
    sc.render.filepath = a.out
    bpy.ops.render.render(write_still=True)
    print('STILL %s took %.1fs' % (a.out, time.time() - t0))
