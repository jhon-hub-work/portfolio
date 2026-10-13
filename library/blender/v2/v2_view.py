"""Debug / review views of a V2 grab blend from extra cameras (hero camera stays untouched).

  blender -b library_v2_green.blend -P v2_view.py -- --frames 40,66,132 --cams hero,top,left,front --mode green
          [--engine wb|cy] [--res 960x540] [--samples 48] [--outdir DIR] [--pre name]
Writes DIR/<pre>_<cam>_f<NNN>.png. Cameras are aimed at the hand/book contact region (index pad of the gripped book),
except 'hero' (the real camera).  wb = Workbench material colours (instant); cy = Cycles (graded look, slower)."""
import sys, os, math, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import bpy, json
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
import v2_cfg as C
import v2_render

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--frames', default='132'); ap.add_argument('--cams', default='hero')
ap.add_argument('--mode', default='green'); ap.add_argument('--engine', default='wb')
ap.add_argument('--res', default='960x540'); ap.add_argument('--samples', type=int, default=48)
ap.add_argument('--outdir', default=os.path.join(HERE, 'tmp')); ap.add_argument('--pre', default='v')
ap.add_argument('--crops', default='', help='json file: add the pixel bbox (hand + gripped book head) of every render, for sheet_compose crops')
ap.add_argument('--lens', type=float, default=0.0)
ap.add_argument('--aim', default='', help='x,y,z world point to aim the extra cameras at (default: gripped book head)')
a = ap.parse_args(argv)
sc = bpy.context.scene
w, h = (int(v) for v in a.res.split('x'))
if a.engine == 'cy':
    v2_render.setup_render(sc, w, h, a.samples, thresh=0.03)
else:
    r = sc.render
    r.engine = 'BLENDER_WORKBENCH'
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    sh = sc.display.shading
    sh.light = 'STUDIO'; sh.color_type = 'MATERIAL'; sh.show_object_outline = False; sh.show_shadows = False
    sh.background_type = 'WORLD'
    sc.world.color = (0.05, 0.05, 0.06)
    r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'; r.image_settings.color_depth = '8'
book = bpy.data.objects[{'green': 'Book2_Moving', 'blue': 'Book1_Code', 'red': 'Book3_Untold'}[a.mode]]
hero = sc.camera
cd = bpy.data.cameras.new('ViewCam')
vc = bpy.data.objects.new('ViewCam', cd)
sc.collection.objects.link(vc)
os.makedirs(a.outdir, exist_ok=True)


def aim_cam(loc, tgt, lens):
    vc.location = Vector(loc)
    vc.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd.lens = lens; cd.sensor_width = 36
    cd.dof.use_dof = False


for fs in a.frames.split(','):
    f = float(fs)
    sc.frame_set(int(math.floor(f)), subframe=f - math.floor(f))
    bpy.context.view_layer.update()
    if a.aim:
        t = Vector(tuple(float(v) for v in a.aim.split(',')))
    else:
        mw = book.matrix_world
        hh = C.HERO[{'green': 'Book2_Moving', 'blue': 'Book1_Code', 'red': 'Book3_Untold'}[a.mode]]['h']
        t = mw @ Vector((0, 0.03, hh - 0.05))
    for cn in a.cams.split(','):
        if cn == 'hero':
            sc.camera = hero
            if a.engine == 'wb':
                cd.dof.use_dof = False
        else:
            if cn == 'top':
                aim_cam(t + Vector((0.0, -0.12, 0.55)), t, a.lens or 50)
            elif cn == 'left':       # from the front-left, slightly above
                aim_cam(t + Vector((-0.40, -0.40, 0.10)), t, a.lens or 60)
            elif cn == 'front':
                aim_cam(t + Vector((0.0, -0.55, 0.05)), t, a.lens or 60)
            elif cn == 'right':      # from the front-right (like the hero camera but closer)
                aim_cam(t + Vector((0.45, -0.35, 0.05)), t, a.lens or 60)
            elif cn == 'back':       # behind the hand looking along the finger side: from the right
                aim_cam(t + Vector((0.50, 0.0, 0.0)), t, a.lens or 60)
            elif cn == 'close':      # tight hero-direction close up
                aim_cam(t + Vector((0.28, -0.22, 0.04)), t, a.lens or 85)
            sc.camera = vc
        sc.render.filepath = os.path.join(a.outdir, '%s_%s_f%03d.png' % (a.pre, cn, int(f)))
        bpy.ops.render.render(write_still=True)
        if a.crops:
            dg = bpy.context.evaluated_depsgraph_get()
            ev = bpy.data.objects['Hand'].evaluated_get(dg); me = ev.to_mesh()
            co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
            Mw = ev.matrix_world; ev.to_mesh_clear()
            # hand verts of the fingers/palm only (z > forearm): keep the 40 % of vertices nearest the index tip
            pts = [Mw @ Vector(c) for c in co]
            tip = bpy.data.objects['HandRig'].matrix_world @ bpy.data.objects['HandRig'].pose.bones['index.03'].tail
            pts = sorted(pts, key=lambda p: (p - tip).length)[:int(len(pts) * 0.45)]
            uv = np.array([world_to_camera_view(sc, sc.camera, p)[:2] for p in pts])
            W, H = sc.render.resolution_x, sc.render.resolution_y
            x0, x1 = uv[:, 0].min() * W, uv[:, 0].max() * W
            y0, y1 = (1 - uv[:, 1].max()) * H, (1 - uv[:, 1].min()) * H
            cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
            hw = max((x1 - x0) * 0.62, 0.30 * W / 2.4); hh = hw * H / W
            box = [int(max(0, cx - hw)), int(max(0, cy - hh)), int(min(W, cx + hw)), int(min(H, cy + hh))]
            d = json.load(open(a.crops)) if os.path.exists(a.crops) else {}
            d[os.path.basename(sc.render.filepath)] = box
            json.dump(d, open(a.crops, 'w'))
        print('VIEW', sc.render.filepath, flush=True)
