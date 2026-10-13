"""Hero books -> web: low-poly shell + pages per book, PBR textures baked from the full-res procedural leather / foil:
base colour (sRGB), tangent normal, roughness + metallic (packed to ORM later). Lighting is NOT baked.

  blender -b work/env_final.blend -P hero_bake.py -- [--tris 6500] [--res 1024] [--books Book1_Code,...]
Output: low-poly objects <name>__web / <name>_pages__web (kept in the saved work/hero_final.blend) and work/tex/<name>_*.png
"""
import sys, os, math, json, argparse, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--tris', type=int, default=6500)
ap.add_argument('--res', type=int, default=1024)
ap.add_argument('--pages-res', type=int, default=512)
ap.add_argument('--books', default=','.join(BOOKS))
ap.add_argument('--samples', type=int, default=16)
ap.add_argument('--out', default=os.path.join(WORK, 'hero_final.blend'))
a = ap.parse_args(argv)

sc = bpy.context.scene
drop_fire_sim()
sc.frame_set(1)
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
cy.use_denoising = False
cy.use_adaptive_sampling = False


from bake_helpers import emit_mat, save_color, save_raw


def bake_to(target, src_mats, img, kind, what=None, extrude=0.004):
    """selected-to-active bake of `kind` ('EMIT'|'NORMAL') from the full-res sources into img (target's material gets the image node)."""
    mat = target.data.materials[0]
    nd = ensure_bake_image(mat, img)
    undos = []
    if kind == 'EMIT':
        undos = [emit_mat(m, what) for m in src_mats]
    srcs = [o for o in bpy.data.objects if o.get('hero_src') == target.get('hero_for')]
    sel_many(srcs + [target], active=target)
    kw = dict(type=kind, margin=8, margin_type='EXTEND', use_selected_to_active=True, cage_extrusion=extrude,
              max_ray_distance=0.01, use_clear=True)
    if kind == 'NORMAL':
        kw.update(normal_space='TANGENT')
    bpy.ops.object.bake(**kw)
    for u in undos:
        u()
    mat.node_tree.nodes.remove(nd)





for nm in a.books.split(','):
    t0 = time.time()
    shell = bpy.data.objects[nm]
    pages = bpy.data.objects[nm + '_pages']
    shell['hero_src'] = nm; pages['hero_src'] = nm + '_pages'
    # ---- low-poly shell
    lp = evaluated_copy(shell, nm + '__web', disable_armature=False)
    n0 = len(lp.data.polygons)
    inner_cull(lp)
    n1, n2 = decimate(lp, target_tris=a.tris)
    print('HERO %s polys %d -> inner culled -> %d tris -> %d tris' % (nm, n0, n1, n2))
    lp['hero_for'] = nm
    lp.parent = None
    # (parent is none already for shells) clear materials, new bake material
    lp.data.materials.clear()
    mat = bpy.data.materials.new('web_' + nm); mat.use_nodes = True
    lp.data.materials.append(mat)
    layout_book_uv(lp, a.res, (0, 0, a.res, a.res))
    # ---- bakes
    R = a.res
    srcm = [s.material for s in shell.material_slots]
    imgs = {}
    for key, nc in (('nrm', True), ('base', False), ('rough', True), ('metal', True)):
        imgs[key] = new_image('%s_%s' % (nm, key), R, R, float_buf=True, noncolor=nc)
    bake_to(lp, srcm, imgs['nrm'], 'NORMAL')
    bake_to(lp, srcm, imgs['base'], 'EMIT', 'Base Color')
    bake_to(lp, srcm, imgs['rough'], 'EMIT', 'Roughness')
    bake_to(lp, srcm, imgs['metal'], 'EMIT', 'Metallic')
    save_raw(imgs['nrm'], os.path.join(TEX, nm + '_nrm.png'))
    save_color(imgs['base'], os.path.join(TEX, nm + '_base.png'))
    save_raw(imgs['rough'], os.path.join(TEX, nm + '_rough.png'))
    save_raw(imgs['metal'], os.path.join(TEX, nm + '_metal.png'))
    # ---- pages: already light, UV-unwrap the culled copy and bake colour only
    pg = evaluated_copy(pages, nm + '_pages__web', disable_armature=False)
    pg.parent = None
    pg.matrix_world = pages.matrix_world.copy()
    bpy.context.view_layer.update()
    pg['hero_for'] = nm + '_pages'
    pg.data.materials.clear()
    pmat = bpy.data.materials.new('web_' + nm + '_pages'); pmat.use_nodes = True
    pg.data.materials.append(pmat)
    while pg.data.uv_layers:
        pg.data.uv_layers.remove(pg.data.uv_layers[0])
    pg.data.uv_layers.new(name='UVMap')
    sel_many([pg])
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
    bpy.ops.object.mode_set(mode='OBJECT')
    pimg = new_image('%s_pages_base' % nm, a.pages_res, a.pages_res, float_buf=True)
    bake_to(pg, [s.material for s in pages.material_slots], pimg, 'EMIT', 'Base Color', extrude=0.002)
    save_color(pimg, os.path.join(TEX, nm + '_pages_base.png'))
    print('HERO %s baked in %.0fs' % (nm, time.time() - t0))

bpy.ops.wm.save_as_mainfile(filepath=a.out)
print('HERO saved', a.out)
