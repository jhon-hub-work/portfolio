"""Hand -> web: Hand skin mesh decimated to ~20k tris (weights + UVs kept) with skin base colour + normal baked from the
full-res procedural skin; cuff pieces decimated + base/normal baked into one atlas; nails / button / holes keep tiny meshes
and become constant materials. Run on hero_final.blend (or env_final.blend).

  blender -b work/hero_final.blend -P hand_bake.py -- [--tris 20000] [--res 1024]
"""
import sys, os, math, json, argparse, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--tris', type=int, default=20000)
ap.add_argument('--res', type=int, default=1024)
ap.add_argument('--cuff-res', type=int, default=512)
ap.add_argument('--cuff-tris', type=int, default=4500)
ap.add_argument('--samples', type=int, default=16)
ap.add_argument('--out', default=os.path.join(WORK, 'hand_final.blend'))
a = ap.parse_args(argv)

from bake_helpers import emit_mat, save_color, save_raw

sc = bpy.context.scene
drop_fire_sim()
for n in ['HandRig'] + HAND_PARTS:       # env_bake hid them (viewport + render) so they would not light the baked env
    o = bpy.data.objects.get(n)
    if o:
        o.hide_render = False; o.hide_viewport = False; o.hide_set(False)
sc.frame_set(1)
cy = sc.cycles
cy.samples = a.samples
cy.use_denoising = False
rig = bpy.data.objects['HandRig']
rig.animation_data_clear()
rig.data.pose_position = 'REST'
for pb in rig.pose.bones:
    pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0); pb.location = (0, 0, 0)
bpy.context.view_layer.update()


def bake_into(target, srcs, img, kind, what=None, clear=True, extrude=0.003):
    mat = target.data.materials[0]
    nd = ensure_bake_image(mat, img)
    undos = []
    if kind == 'EMIT':
        for s in srcs:
            for sl in s.material_slots:
                undos.append(emit_mat(sl.material, what))
    sel_many(list(srcs) + [target], active=target)
    kw = dict(type=kind, margin=6, margin_type='EXTEND', use_selected_to_active=True, cage_extrusion=extrude,
              max_ray_distance=0.01, use_clear=clear)
    if kind == 'NORMAL':
        kw.update(normal_space='TANGENT')
    bpy.ops.object.bake(**kw)
    for u in undos:
        u()
    mat.node_tree.nodes.remove(nd)


def new_web_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m


def attach_armature(ob):
    ob.parent = rig
    md = ob.modifiers.new('Armature', 'ARMATURE'); md.object = rig


def unwrap_multi(objs, margin=0.004, angle=66):
    for o in objs:
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])
        o.data.uv_layers.new(name='UVMap')
    sel_many(objs)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, scale_to_bounds=False)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')


t0 = time.time()
# ------------------------------------------------------------------ skin
hand = bpy.data.objects['Hand']
sub = hand.modifiers['Subsurf']
sub.levels = 2; sub.render_levels = 2
hand_lp = evaluated_copy(hand, 'Hand__web', disable_armature=True)
for m in hand.modifiers:
    if m.type == 'ARMATURE':
        m.show_viewport = True
n1, n2 = decimate(hand_lp, target_tris=a.tris)
print('HAND skin tris %d -> %d' % (n1, n2))
hand_lp.data.materials.clear()
hand_lp.data.materials.append(new_web_mat('web_skin'))
# the evaluated copy keeps its UVs; check they are usable (non-overlapping coverage)
uvl = hand_lp.data.uv_layers
print('HAND uv layers', [u.name for u in uvl])
# weights sanity
nz = sum(1 for v in hand_lp.data.vertices if len(v.groups) > 0)
print('HAND weighted verts %d / %d' % (nz, len(hand_lp.data.vertices)))
img_n = new_image('hand_nrm', a.res, a.res, float_buf=True, noncolor=True)
img_b = new_image('hand_base', a.res, a.res, float_buf=True)
bake_into(hand_lp, [hand], img_n, 'NORMAL', extrude=0.004)
bake_into(hand_lp, [hand], img_b, 'EMIT', 'Base Color', extrude=0.004)
save_raw(img_n, os.path.join(TEX, 'hand_nrm.png'))
save_color(img_b, os.path.join(TEX, 'hand_base.png'))
print('HAND skin baked %.0fs' % (time.time() - t0))

# ------------------------------------------------------------------ cuff pieces (rigid on the forearm bone)
cuff_names = ['Cuff_Band', 'Cuff_Flap', 'Cuff_Sleeve']
cuff_lp = []
for nm in cuff_names:
    src = bpy.data.objects[nm]
    cp = evaluated_copy(src, nm + '__web', disable_armature=True)
    for m in src.modifiers:
        if m.type == 'ARMATURE':
            m.show_viewport = True
    if nm == 'Cuff_Sleeve':
        decimate(cp, target_tris=a.cuff_tris)
    cp.data.materials.clear()
    cp.data.materials.append(new_web_mat('web_cuff'))
    cuff_lp.append(cp)
unwrap_multi(cuff_lp)
ci_b = new_image('cuff_base', a.cuff_res, a.cuff_res, float_buf=True)
ci_n = new_image('cuff_nrm', a.cuff_res, a.cuff_res, float_buf=True, noncolor=True)
for i, (cp, nm) in enumerate(zip(cuff_lp, cuff_names)):
    src = bpy.data.objects[nm]
    bake_into(cp, [src], ci_n, 'NORMAL', clear=(i == 0), extrude=0.003)
    bake_into(cp, [src], ci_b, 'EMIT', 'Base Color', clear=(i == 0), extrude=0.003)
save_raw(ci_n, os.path.join(TEX, 'cuff_nrm.png'))
save_color(ci_b, os.path.join(TEX, 'cuff_base.png'))
print('HAND cuff baked')

# ------------------------------------------------------------------ swap: originals out, web parts in
def web_name(o):
    return o.name[:-5] if o.name.endswith('__web') else o.name


for nm in ['Hand'] + cuff_names:
    bpy.data.objects.remove(bpy.data.objects[nm], do_unlink=True)
for o in [hand_lp] + cuff_lp:
    o.name = web_name(o)
    o.data.name = o.name
    attach_armature(o)
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.matrix_basis = Matrix.Identity(4)
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=a.out)
print('HAND saved', a.out, 'total %.0fs' % (time.time() - t0))
