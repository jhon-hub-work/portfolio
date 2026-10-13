"""Render a V2 grab blend (library_v2_<mode>.blend) from the static hero camera.

  blender -b library_v2_green.blend -P render_hands.py -- --kind grab|putback|still --mode green --outdir DIR
                                        [--res 1280x720] [--samples 64] [--frame 132 --out x.png] [--thresh 0.03]

grab    : frames 1..END (24 fps)                         -> DIR/f_0001.png ...
putback : the grab played backwards, END -> 78 then 56 -> 1 at 2.5x (fractional frames) -> DIR/f_0001.png ...
still   : one frame (default the grip frame 132) -> --out
Resumable: frames that already exist are skipped. 16-bit PNG, graded afterwards by make_hands.py (grade_v2.py)."""
import sys, os, math, time, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import bpy
import v2_render
import v2_anim as A

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--kind', default='grab', choices=['grab', 'putback', 'still'])
ap.add_argument('--mode', default='green')
ap.add_argument('--res', default='1280x720'); ap.add_argument('--samples', type=int, default=64)
ap.add_argument('--thresh', type=float, default=0.03)
ap.add_argument('--outdir', default=''); ap.add_argument('--out', default='')
ap.add_argument('--frame', type=float, default=132)
a = ap.parse_args(argv)
sc = bpy.context.scene
w, h = (int(v) for v in a.res.split('x'))
v2_render.setup_render(sc, w, h, a.samples, thresh=a.thresh)
END = A.F_END[a.mode]


def putback_frames():
    out, f = [], float(END)
    while f >= 78 - 1e-6:
        out.append(f); f -= 2.5
    f = 56.0
    while f >= 1 - 1e-6:
        out.append(f); f -= 2.5
    return out


def set_frame(f):
    sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f))


if a.kind == 'still':
    set_frame(a.frame)
    sc.render.filepath = a.out
    t0 = time.time(); bpy.ops.render.render(write_still=True)
    print('STILL %s took %.1fs' % (a.out, time.time() - t0))
else:
    frames = list(range(1, END + 1)) if a.kind == 'grab' else putback_frames()
    os.makedirs(a.outdir, exist_ok=True)
    t0 = time.time()
    for i, f in enumerate(frames, 1):
        path = os.path.join(a.outdir, 'f_%04d.png' % i)
        if os.path.exists(path) and os.path.getsize(path) > 50000:
            continue
        set_frame(f)
        sc.render.filepath = path
        bpy.ops.render.render(write_still=True)
        if i % 10 == 0:
            print('frame %d/%d (src %.1f) elapsed %.0fs' % (i, len(frames), f, time.time() - t0), flush=True)
    print('DONE %s %d frames in %.0fs' % (a.kind, len(frames), time.time() - t0))
