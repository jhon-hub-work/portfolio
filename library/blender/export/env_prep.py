"""Env step 1: replace the static environment by low-poly copies (modifiers applied, cropped to the view frustum, inner / back
faces dropped, decimated).  Planks / wall / fire get a packed UV atlas each; every background book (shell + its page block joined)
gets a hand-laid tile in the books atlas.  The copies keep their parent + materials, so the procedural look (object-space
coordinates) is unchanged; env_bake.py then bakes the fire-lit result into the atlases.

  blender -b work/green.blend -P env_prep.py -- [--out work/env_prep.blend] [--book-tris 900]
"""
import sys, os, math, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--out', default=os.path.join(WORK, 'env_prep.blend'))
ap.add_argument('--frame', type=int, default=int(os.environ.get('BAKE_FRAME', 94)))
ap.add_argument('--book-tris', type=int, default=900)
ap.add_argument('--books-res', type=int, default=2048)
a = ap.parse_args(argv)

sc = bpy.context.scene
sc.frame_set(a.frame)
cam = set_hero_cam(sc)
bpy.context.view_layer.update()
planes = frustum_planes(sc, cam)

SHELF = ['Upright_L', 'Upright_R', 'Shelf_Mid', 'Shelf_Up', 'Shelf_Low', 'Back_Fill', 'Back_Planks', 'Bowl']
WALL = ['WallPlank_%d' % i for i in range(6)] + ['WallBrace_1', 'WallBrace_-1', 'WallBlock', 'Mantel', 'FireBack', 'FireJamb', 'Hearth']
FIRE = ['Grate', 'Log1', 'Log2', 'Log3', 'Embers']
BOOK_PREFIX = ('Far_', 'Back_', 'Up_', 'LowFlat_', 'LowPile_')
BOOKS_ENV = sorted(o.name for o in bpy.data.objects if o.type == 'MESH' and o.name.startswith(BOOK_PREFIX)
                   and not o.name.endswith('_pages') and o.name not in ('Back_Fill', 'Back_Planks'))
GROUPS = {'shelf': SHELF, 'wall': WALL, 'fire': FIRE, 'books': BOOKS_ENV}
TRIS = {'Embers': 1800, 'Grate': 1200, 'Log1': 1200, 'Log2': 1200, 'Log3': 1200, 'Bowl': 500}




def keep_visible_pages(ob):
    """Page block: only the fore-edge and the head / tail faces can ever be seen."""
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bad = [f for f in bm.faces if not (f.normal.y > 0.5 or abs(f.normal.z) > 0.5)]
    bmesh.ops.delete(bm, geom=bad, context='FACES')
    bm.to_mesh(ob.data); bm.free()


made = {}
stats = []
for gname, names in GROUPS.items():
    objs = []
    for nm in names:
        src = bpy.data.objects.get(nm)
        if src is None:
            print('ENVPREP missing', nm); continue
        cp = evaluated_copy(src, nm + '_lp', disable_armature=False)
        t_before = len(cp.data.polygons)
        is_book = gname == 'books'
        if is_book:
            inner_cull(cp)
            decimate(cp, target_tris=a.book_tris)
            pg_src = bpy.data.objects[nm + '_pages']
            pg = evaluated_copy(pg_src, nm + '_pg_lp', disable_armature=False)
            pg.parent = None
            pg.matrix_world = pg_src.matrix_world.copy()
            bpy.context.view_layer.update()
            keep_visible_pages(pg)
            sel_many([cp, pg], active=cp)
            bpy.ops.object.join()
            cp = bpy.context.view_layer.objects.active
        if gname == 'shelf' or (gname == 'wall'):
            crop_to_frustum(cp, planes)
        nb = cull_backfaces(cp, cam.location, thr=0.25)
        if len(cp.data.polygons) == 0:
            bpy.data.objects.remove(cp, do_unlink=True); print('ENVPREP empty after cull', nm); continue
        if nm in TRIS:
            decimate(cp, target_tris=TRIS[nm])
        cp.data.calc_loop_triangles()
        stats.append((gname, nm, t_before, len(cp.data.loop_triangles)))
        objs.append((src, cp))
    made[gname] = objs
print('ENVPREP tris per group', {g: sum(s[3] for s in stats if s[0] == g) for g in GROUPS})

# ---- UV
for gname, objs in made.items():
    cps = [cp for _, cp in objs]
    if gname == 'books':
        R = a.books_res
        cols = 6
        rows = int(math.ceil(len(cps) / cols))
        tw, th = R / cols, R / rows
        for i, cp in enumerate(cps):
            info = layout_book_uv(cp, R, ((i % cols) * tw, (i // cols) * th, tw, th))
        print('ENVPREP books atlas', R, 'tile', int(tw), 'x', int(th), 'last tile info', {k: round(v, 2) for k, v in info.items()})
        continue
    for cp in cps:
        while cp.data.uv_layers:
            cp.data.uv_layers.remove(cp.data.uv_layers[0])
        cp.data.uv_layers.new(name='UVMap')
    sel_many(cps)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin=0.0025)
    bpy.ops.object.mode_set(mode='OBJECT')
    print('ENVPREP group', gname, 'objects', len(cps))

# originals out of the way (deleted so lighting / shadows come from the low-poly only)
src_names = []
for gname, objs in made.items():
    for src, cp in objs:
        src_names.append(src.name)
        cp['env_group'] = gname
for nm in src_names:
    ob = bpy.data.objects.get(nm)
    if ob:
        bpy.data.objects.remove(ob, do_unlink=True)
    pg = bpy.data.objects.get(nm + '_pages')
    if pg:
        bpy.data.objects.remove(pg, do_unlink=True)
for gname, objs in made.items():
    for src, cp in objs:
        pass
for o in bpy.data.objects:
    if o.get('env_group'):
        o.name = o.name.replace('_lp', '__lp')
bpy.ops.wm.save_as_mainfile(filepath=a.out)
json.dump(stats, open(os.path.join(WORK, 'env_prep_stats.json'), 'w'))
print('ENVPREP saved', a.out)
