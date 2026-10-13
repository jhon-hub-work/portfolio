"""Final assembly + glTF export. Run on the last stage blend (hand_final.blend: env_final -> hero_final -> hand_final chain).

  blender -b work/hand_final.blend -P assemble.py -- --out work/scene_raw.glb

Builds the web materials from work/tex, names the nodes per WEB_CONTRACT (Book1_Code, Book2_Moving, Book3_Untold, HandRig, Hand,
Camera, FireAnchor, FireCard), builds the three baked clips as NLA tracks and exports a plain GLB (compression is done by
tools/post_glb.mjs).
"""
import sys, os, math, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *
import anim_build

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--out', default=os.path.join(WORK, 'scene_raw.glb'))
ap.add_argument('--save', default=os.path.join(WORK, 'scene_assembled.blend'))
a = ap.parse_args(argv)

sc = bpy.context.scene
rig = bpy.data.objects['HandRig']
rig.animation_data_clear()
rig.data.pose_position = 'POSE'
for pb in rig.pose.bones:
    pb.rotation_mode = 'XYZ'; pb.rotation_euler = (0, 0, 0); pb.location = (0, 0, 0)


def img(path, cs):
    im = bpy.data.images.load(path, check_existing=True)
    im.colorspace_settings.name = cs
    return im


def pbr(name, base=None, nrm=None, orm=None, color=None, rough=0.6, metal=0.0, coat=0.0, spec=0.5, nrm_strength=1.0, sheen=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type not in ('OUTPUT_MATERIAL', 'BSDF_PRINCIPLED'):
            nt.nodes.remove(n)
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    p.inputs['Specular IOR Level'].default_value = spec
    p.inputs['Coat Weight'].default_value = coat
    p.inputs['Sheen Weight'].default_value = sheen
    if color is not None:
        p.inputs['Base Color'].default_value = color
    if base:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(base, 'sRGB')
        nt.links.new(t.outputs['Color'], p.inputs['Base Color'])
    if nrm:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(nrm, 'Non-Color')
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = nrm_strength
        nt.links.new(t.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], p.inputs['Normal'])
    if orm:
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = img(orm, 'Non-Color')
        sp = nt.nodes.new('ShaderNodeSeparateColor')
        nt.links.new(t.outputs['Color'], sp.inputs['Color'])
        nt.links.new(sp.outputs['Green'], p.inputs['Roughness'])
        nt.links.new(sp.outputs['Blue'], p.inputs['Metallic'])
    return m


def srgb(r, g, b):
    f = lambda c: ((c / 255 / 12.92) if c / 255 <= 0.04045 else (((c / 255) + 0.055) / 1.055) ** 2.4)
    return (f(r), f(g), f(b), 1.0)


# ---------------------------------------------------------------- hero books
books = {}
for nm in BOOKS:
    sh = bpy.data.objects[nm + '__web']; pg = bpy.data.objects[nm + '_pages__web']
    for o in (bpy.data.objects.get(nm), bpy.data.objects.get(nm + '_pages')):
        if o:
            bpy.data.objects.remove(o, do_unlink=True)
    sh.name = nm; sh.data.name = nm
    pg.name = nm + '_pages'; pg.data.name = nm + '_pages'
    sh.data.materials.clear(); pg.data.materials.clear()
    sh.data.materials.append(pbr('mat_' + nm, base=os.path.join(TEX, nm + '_base.png'), nrm=os.path.join(TEX, nm + '_nrm.png'),
                                 orm=os.path.join(TEX, nm + '_orm.png'), rough=0.6, metal=0.0))
    pg.data.materials.append(pbr('mat_' + nm + '_pages', base=os.path.join(TEX, nm + '_pages_base.png'), rough=0.85, spec=0.2))
    for p in sh.data.polygons: p.material_index = 0
    for p in pg.data.polygons: p.material_index = 0
    pg.parent = sh
    pg.matrix_parent_inverse = Matrix.Identity(4)
    pg.matrix_basis = Matrix.Identity(4)
    books[nm] = sh

# ---------------------------------------------------------------- hand
hand = bpy.data.objects['Hand']
hand.data.materials.clear()
hand.data.materials.append(pbr('mat_skin', base=os.path.join(TEX, 'hand_base_web.png'), nrm=os.path.join(TEX, 'hand_nrm.png'),
                               rough=0.52, spec=0.45, sheen=0.25, nrm_strength=0.8))
for p in hand.data.polygons: p.material_index = 0
cuff_mat = pbr('mat_cuff', base=os.path.join(TEX, 'cuff_base.png'), nrm=os.path.join(TEX, 'cuff_nrm.png'), rough=0.8, spec=0.2, sheen=0.4)
for nm in ('Cuff_Band', 'Cuff_Flap', 'Cuff_Sleeve'):
    o = bpy.data.objects[nm]
    o.data.materials.clear(); o.data.materials.append(cuff_mat)
    for p in o.data.polygons: p.material_index = 0
nail_mat = pbr('mat_nail', color=srgb(222, 160, 150), rough=0.28, spec=0.5, coat=0.4)
for nm in ('Nail_index', 'Nail_middle', 'Nail_ring', 'Nail_pinky', 'Nail_thumb'):
    o = bpy.data.objects[nm]
    o.data.materials.clear(); o.data.materials.append(nail_mat)
    for p in o.data.polygons: p.material_index = 0
b = bpy.data.objects['Cuff_Button']; b.data.materials.clear(); b.data.materials.append(pbr('mat_button', color=srgb(222, 214, 196), rough=0.28, coat=0.3))
for p in b.data.polygons: p.material_index = 0
b = bpy.data.objects['Cuff_ButtonHoles']; b.data.materials.clear(); b.data.materials.append(pbr('mat_buttonholes', color=srgb(30, 26, 22), rough=0.5))
for p in b.data.polygons: p.material_index = 0

# ---------------------------------------------------------------- camera (+ the numbers the site needs to match the Cycles framing)
cam = set_hero_cam(sc, wide=True)
cd = cam.data
sc.render.resolution_x, sc.render.resolution_y = 1600, 900
cd.clip_start = 0.05; cd.clip_end = 20.0
cam['lens_mm'] = cd.lens
cam['sensor_fit'] = cd.sensor_fit
cam['sensor_height_mm'] = cd.sensor_height
cam['shift_y'] = cd.shift_y
cam['shift_x'] = cd.shift_x
cam['yfov_deg'] = math.degrees(2 * math.atan(cd.sensor_height / (2 * cd.lens)))
cam['note'] = 'Blender lens shift_y is a fraction of the sensor height (vertical fit); the glTF camera cannot carry it'

# ---------------------------------------------------------------- fire anchor + card
rigf = bpy.data.objects.get('FireRig')
if rigf:
    bpy.context.view_layer.update()
    anchor_w = rigf.matrix_world @ Vector((0.0, 0.0, 0.275))
else:
    anchor_w = Vector((0, 0, 0))
anchor = bpy.data.objects.new('FireAnchor', None)
anchor.empty_display_type = 'PLAIN_AXES'; anchor.empty_display_size = 0.05
sc.collection.objects.link(anchor)
anchor.location = anchor_w
fc_path = os.path.join(WORK, 'fire_card.json')
if os.path.exists(fc_path):
    fc = json.load(open(fc_path))
    me = bpy.data.meshes.new('FireCard')
    w, h = fc['size_m']
    me.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name='UVMap')
    for lp, (u, v) in zip(me.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        uv.data[lp.index].uv = (u, v)
    card = bpy.data.objects.new('FireCard', me)
    sc.collection.objects.link(card)
    card.rotation_mode = 'QUATERNION'
    card.location = Vector(fc['center'])
    card.rotation_quaternion = Quaternion(fc['quat'])
    me.materials.append(pbr('mat_firecard', base=os.path.join(TEX, 'firecard_placeholder.png'), rough=1.0))     # a texture so the exporter writes TEXCOORD_0
    card['loop_size_px'] = [fc['loop_px'][0] + fc['loop_px'][0] % 2, fc['loop_px'][1]] if fc.get('loop_px') else None     # the videos are padded to even sizes
    card['blend'] = 'additive'

# ---------------------------------------------------------------- extras the site can read from node.userData
for o in bpy.data.objects:
    if o.name.startswith('Env_'):
        o['baked_lighting'] = True
        o['note'] = ('base colour = the fire-lit Cycles render projected into the atlas (display-referred, flames removed, no flame light '
                     'left to add): show it unlit (emissiveMap = map, emissive white, colour black) and add the flicker to emissiveIntensity')
for nm, lab, col in (('Book1_Code', 'Code & Automation', 'blue'), ('Book2_Moving', 'Moving Pictures', 'green'), ('Book3_Untold', 'Untold Chapters', 'red')):
    books[nm]['click_target'] = True; books[nm]['label'] = lab; books[nm]['cover'] = col
    bpy.data.objects[nm + '_pages']['part_of'] = nm
bpy.data.objects['FireAnchor']['note'] = 'flame centre: put the flickering point light here (fire_light.json drives its intensity)'
if bpy.data.objects.get('FireCard'):
    bpy.data.objects['FireCard']['note'] = 'plane parallel to the hero camera; play fire_loop.webm/mp4 on it with additive blending, no depth write'
bpy.data.objects['HandRig']['note'] = 'hide (visible = false) while no grab clip is playing: at rest the sleeve touches the right frame edge (16:9) and shows on ultra-wide screens'

# ---------------------------------------------------------------- animations
info = anim_build.build(rig, books, anim_build.load_clips())

# ---------------------------------------------------------------- export
for o in bpy.data.objects:
    if o.type == 'MESH':
        if o.data.validate(verbose=True):
            print('ASSEMBLE mesh fixed by validate()', o.name)
keep = set(['HandRig', 'Camera', 'FireAnchor', 'FireCard'] + list(books) + [b + '_pages' for b in books] + HAND_PARTS)
keep |= {o.name for o in bpy.data.objects if o.name.startswith('Env_')}
for o in list(bpy.data.objects):
    if o.name not in keep:
        bpy.data.objects.remove(o, do_unlink=True)
for o in bpy.data.objects:
    if o.type == 'MESH' and o.animation_data and o.name not in books:
        o.animation_data_clear()
bpy.ops.wm.save_as_mainfile(filepath=a.save)
sc.frame_set(-10)      # outside every NLA strip: node rest transforms = frame-1 rest pose set by anim_build
bpy.ops.object.select_all(action='SELECT')
rna = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
kw = dict(filepath=a.out, export_format='GLB', use_selection=True, export_animations=True, export_animation_mode='NLA_TRACKS',
          export_force_sampling=True, export_skins=True, export_apply=False, export_cameras=True, export_lights=False,
          export_yup=True, export_image_format='AUTO', export_materials='EXPORT', export_extras=True, export_normals=True,
          export_texcoords=True, export_tangents=False, export_vertex_color='NONE', export_attributes=False,
          export_optimize_animation_size=False)
kw = {k: v for k, v in kw.items() if k in rna or k == 'filepath'}
print('ASSEMBLE dropped export args', [k for k in ('export_vertex_color', 'export_attributes') if k not in rna])
bpy.ops.export_scene.gltf(**kw)
print('ASSEMBLE exported', a.out, os.path.getsize(a.out))
json.dump(info, open(os.path.join(WORK, 'anim_info.json'), 'w'))
