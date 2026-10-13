"""Env step 2: bake the fire-lit look (diffuse + direct + indirect + emission, i.e. what Cycles renders on the matte surfaces)
into one atlas per group, saved display-referred (the scene's Filmic look) as work/tex/atlas_<group>.png.

  blender -b work/env_prep.blend -P env_bake.py -- --groups shelf,wall,books --res 2048,1024,2048 --samples 512 [--frame 94]
"""
import sys, os, math, json, argparse, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--groups', default='shelf,wall,books')
ap.add_argument('--res', default='2048,1024,2048')
ap.add_argument('--samples', type=int, default=512)
ap.add_argument('--frame', type=int, default=94)
ap.add_argument('--suffix', default='')
ap.add_argument('--glossy', action='store_true')
ap.add_argument('--out', default=os.path.join(WORK, 'env_baked.blend'))
a = ap.parse_args(argv)

sc = bpy.context.scene
sc.frame_set(a.frame)
# the hand is off-screen at rest: it must not cast light / shadow into the baked environment
for n in ['HandRig'] + HAND_PARTS:
    ob = bpy.data.objects.get(n)
    if ob:
        ob.hide_render = True; ob.hide_viewport = True
r = sc.render
r.engine = 'CYCLES'
cy = sc.cycles
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.refresh_devices()
for d in prefs.devices:
    d.use = (d.type == 'OPTIX')
cy.device = 'GPU'
cy.samples = a.samples
cy.use_adaptive_sampling = False
cy.use_denoising = False
cy.sample_clamp_indirect = 8
cy.sample_clamp_direct = 0
print('ENVBAKE view', sc.view_settings.view_transform, sc.view_settings.look, sc.view_settings.exposure, 'frame', a.frame)

res = dict(zip(a.groups.split(','), [int(v) for v in a.res.split(',')]))
for g, R in res.items():
    objs = [o for o in bpy.data.objects if o.get('env_group') == g]
    # texel density report
    area = 0.0
    for o in objs:
        mw = o.matrix_world
        me = o.data
        for p in me.polygons:
            pts = [mw @ me.vertices[v].co for v in p.vertices]
            for i in range(1, len(pts) - 1):
                area += ((pts[i] - pts[0]).cross(pts[i + 1] - pts[0])).length / 2
    uva = 0.0
    for o in objs:
        uv = o.data.uv_layers[0]
        for p in o.data.polygons:
            pts = [uv.data[l].uv for l in p.loop_indices]
            ar = sum(pts[i].x * pts[(i + 1) % len(pts)].y - pts[(i + 1) % len(pts)].x * pts[i].y for i in range(len(pts)))
            uva += abs(ar) / 2
    print('ENVBAKE group %s objs %d world area %.3f m2, uv coverage %.2f -> %.0f px/m at %d' % (g, len(objs), area, uva, R * math.sqrt(uva / max(area, 1e-9)), R))
    img = new_image('atlas_' + g, R, R, color=(0, 0, 0, 1), float_buf=True)
    mats = []
    for o in objs:
        for s in o.material_slots:
            if s.material and s.material not in mats:
                mats.append(s.material)
    for m in mats:
        ensure_bake_image(m, img)
    sel_many(objs)
    t0 = time.time()
    pf = {'DIRECT', 'INDIRECT', 'DIFFUSE', 'EMIT', 'COLOR'} | ({'GLOSSY'} if a.glossy else set())
    bpy.ops.object.bake(type='COMBINED', pass_filter=pf, margin=8,
                        margin_type='EXTEND', use_clear=True)
    print('ENVBAKE baked %s in %.0fs' % (g, time.time() - t0))
    p = os.path.join(TEX, 'atlas_%s%s.png' % (g, a.suffix))
    save_image(img, p)
    img.file_format = 'OPEN_EXR'; img.filepath_raw = os.path.join(TEX, 'atlas_%s%s.exr' % (g, a.suffix)); img.save()      # linear, for env_retone.py
    print('ENVBAKE saved', p)
    for m in mats:
        nd = m.node_tree.nodes.get('BakeTarget')
        if nd:
            m.node_tree.nodes.remove(nd)
bpy.ops.wm.save_as_mainfile(filepath=a.out)
