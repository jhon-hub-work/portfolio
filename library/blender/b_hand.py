"""Hero hand: Blender 'Human Base Meshes' realistic hand (CC0) + extended forearm, armature rig,
skin shader, nails, rolled linen cuff. Pose is done with the rig (pose bones), modifiers stay live.

Bone layout (all separate segments so Phase 3 can do small moves):
  root > forearm > hand (wrist) > {thumb.01-03, index.01-03, middle.01-03, ring.01-03, pinky.01-03}
Rest space = bundle space: fingers point -Z, dorsum faces -Y, thumb +X, forearm up +Z. Right hand.
Flexion = rotate pose bone about local X (positive curls toward the palm, +Y).
"""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix, Euler
from b_common import *

BUNDLE = os.path.join(ASSETS, 'human-base-meshes', 'x', 'human-base-meshes-bundle-v1.4.1',
                      'human_base_meshes_bundle.blend')

# finger specs: name -> (x centre, half width, z of MCP, PIP, DIP, TIP)
FINGERS = {
    'pinky':  (-0.047, 0.012, -0.092, -0.126, -0.147, -0.172),
    'ring':   (-0.013, 0.011, -0.092, -0.137, -0.164, -0.195),
    'middle': (0.017, 0.011, -0.090, -0.142, -0.172, -0.206),
    'index':  (0.052, 0.011, -0.093, -0.139, -0.168, -0.197),
}
# thumb joints (CMC, MCP, IP, tip) in bundle space
THUMB = [(0.040, 0.010, -0.030), (0.062, 0.020, -0.066), (0.078, 0.022, -0.092), (0.084, 0.022, -0.116)]

# World placement: wrist position and forearm direction (elbow direction) in world space.
HAND_SCALE = 1.354
WRIST_WORLD = Vector((0.283, -0.054, 0.146))
FOREARM_DIR = Vector((0.8351, -0.0531, -0.5475))      # wrist -> elbow, lower right (arm comes in from the right)
ROLL = -69.833                                    # roll about the forearm axis (deg); -90 = palm down, thumb toward camera

# Pose (degrees). Flexion about local X; abd = rotation about local Z (spread).
POSE = {   # master hook pose on the GREEN book (fitted in pixel space by fit_hand.py)
    'hand':      dict(x=-19.2, y=-12, z=22.4),
    'index.01':  dict(x=0, z=-15), 'index.02': dict(x=21.2), 'index.03': dict(x=57.6),
    'middle.01': dict(x=50), 'middle.02': dict(x=70), 'middle.03': dict(x=40),
    'ring.01':   dict(x=90), 'ring.02': dict(x=100), 'ring.03': dict(x=45),
    'pinky.01':  dict(x=90), 'pinky.02': dict(x=100), 'pinky.03': dict(x=55.4),
    'thumb.01':  dict(x=37.5, z=19.9), 'thumb.02': dict(x=16), 'thumb.03': dict(x=5.6),
}


def load_hand_mesh(coll):
    with bpy.data.libraries.load(BUNDLE, link=False) as (src, dst):
        dst.objects = ['Hand  - Realistic']
    ob = dst.objects[0]
    ob.name = 'Hand'
    coll.objects.link(ob)
    ob.modifiers.clear()
    ob.parent = None
    ob.location = (0, 0, 0); ob.rotation_euler = (0, 0, 0); ob.scale = (1, 1, 1)
    ob.data.name = 'Hand_mesh'
    # extend the forearm so the cuff / sleeve has something to sit on
    bm = bmesh.new(); bm.from_mesh(ob.data)
    top = max(v.co.z for v in bm.verts)
    cap = [f for f in bm.faces if len(f.verts) > 4 and f.calc_center_median().z > top - 0.02]
    if cap:                                   # base mesh is closed at the forearm: open it
        bmesh.ops.delete(bm, geom=cap, context='FACES_ONLY')
    ring = [e for e in bm.edges if e.is_boundary]
    print('HAND forearm ring edges', len(ring), 'cap faces', len(cap))
    steps = [(0.04, 1.06), (0.05, 1.07), (0.06, 1.07), (0.06, 1.06)]
    for dz, sc in steps:
        ret = bmesh.ops.extrude_edge_only(bm, edges=ring)
        nv = [g for g in ret['geom'] if isinstance(g, bmesh.types.BMVert)]
        ne = [g for g in ret['geom'] if isinstance(g, bmesh.types.BMEdge) and g.is_boundary]
        cen = sum((v.co for v in nv), Vector()) / len(nv)
        for v in nv:
            v.co = cen + Vector(((v.co.x - cen.x) * sc, (v.co.y - cen.y) * sc, dz))
        ring = ne
    bmesh.ops.contextual_create(bm, geom=ring)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()
    for p in ob.data.polygons:
        p.use_smooth = True
    sub = ob.modifiers.new('Subsurf', 'SUBSURF')
    sub.levels = 1; sub.render_levels = 2
    return ob


def mesh_centroid(ob, x_c, x_w, z, zw=0.006):
    pts = [v.co for v in ob.data.vertices if abs(v.co.z - z) < zw and abs(v.co.x - x_c) < x_w]
    if not pts:
        return Vector((x_c, 0.0, z))
    return Vector((sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts), z))


def build_armature(ob, coll):
    arm = bpy.data.armatures.new('HandRig')
    ao = bpy.data.objects.new('HandRig', arm)
    coll.objects.link(ao)
    bpy.context.view_layer.objects.active = ao
    bpy.ops.object.mode_set(mode='EDIT')
    E = arm.edit_bones

    def bone(name, head, tail, parent=None, deform=True):
        b = E.new(name)
        b.head, b.tail = Vector(head), Vector(tail)
        b.align_roll(Vector((0, 1, 0)))
        b.use_deform = deform
        if parent:
            b.parent = E[parent]
        return b

    bone('root', (0, 0.0, 0.02), (0, 0.0, 0.0), deform=False)
    bone('forearm', (0, 0, 0.26), (0, 0, 0.0), 'root')
    bone('hand', (0, 0.0, 0.0), (0.012, 0.0, -0.086), 'forearm')
    tips = {}
    for nm, (xc, xw, zm, zp, zd, zt) in FINGERS.items():
        pts = [mesh_centroid(ob, xc, xw, z) for z in (zm, zp, zd)]
        pts[0].y -= 0.0
        tip = mesh_centroid(ob, xc, xw, zt + 0.002, 0.004)
        pts.append(tip)
        par = 'hand'
        for i in range(3):
            b = bone('%s.0%d' % (nm, i + 1), pts[i], pts[i + 1], par)
            par = b.name
        tips[nm] = pts
    par = 'hand'
    for i in range(3):
        b = bone('thumb.0%d' % (i + 1), THUMB[i], THUMB[i + 1], par)
        par = b.name
    bpy.ops.object.mode_set(mode='OBJECT')
    return ao


def weights_auto(ob, ao):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True); ao.select_set(True)
    bpy.context.view_layer.objects.active = ao
    bpy.ops.object.parent_set(type='ARMATURE_AUTO')
    # sanity: every vertex weighted?
    n0 = sum(1 for v in ob.data.vertices if not v.groups)
    print('HAND weights: %d verts without weights, %d groups' % (n0, len(ob.vertex_groups)))
    return n0


def skin_mat(bbmin, dims):
    mb = MB('Skin')
    tc = mb.node('ShaderNodeTexCoord', -2200, 0)
    mp = mb.node('ShaderNodeMapping', -1950, 0)
    # Generated coords are normalised to the bbox -> scale to metres so noise scales are physical
    mp.inputs['Scale'].default_value = tuple(dims)       # generated 0..1 -> bundle-space metres exactly
    mp.inputs['Location'].default_value = tuple(bbmin)
    mb.link(tc, 'Generated', mp, 'Vector')
    # redness attribute: knuckles + fingertips redder
    red = mb.node('ShaderNodeAttribute', -1950, -250, attribute_name='redness')
    nz = mb.node('ShaderNodeTexNoise', -1700, -250)
    nz.inputs['Scale'].default_value = 70; nz.inputs['Detail'].default_value = 5
    mb.link(mp, 'Vector', nz, 'Vector')
    tone = mb.mapr((nz, 'Fac'), 0.3, 0.7, 0, 1, x=-1450, y=-250)
    base_a = srgb(176, 138, 126)          # lighter
    base_b = srgb(158, 120, 112)           # ruddier
    red_c = srgb(150, 88, 82)
    c = mb.mix('MIX', base_a, base_b, tone, x=-1250, y=0)
    c = mb.mix('MIX', c, red_c, mb.math('MULTIPLY', (red, 'Fac'), 0.75, x=-1250, y=-250), x=-1050, y=0)
    hp = mb.node('ShaderNodeTexNoise', -1700, -650); hp.inputs['Scale'].default_value = 38; hp.inputs['Detail'].default_value = 4
    mb.link(mp, 'Vector', hp, 'Vector')
    c = mb.mix('MIX', c, srgb(176, 142, 112), mb.mapr((hp, 'Fac'), 0.40, 0.65, 0.0, 0.5, x=-1250, y=-650), x=-950, y=-100)
    c = mb.mix('MIX', c, srgb(176, 112, 112), mb.mapr((hp, 'Fac'), 0.60, 0.8, 0.0, 0.35, x=-1250, y=-720), x=-900, y=-120)
    # fine mottling / freckle-ish variation
    nz2 = mb.node('ShaderNodeTexNoise', -1700, -500)
    nz2.inputs['Scale'].default_value = 400; nz2.inputs['Detail'].default_value = 3
    mb.link(mp, 'Vector', nz2, 'Vector')
    mot = mb.mapr((nz2, 'Fac'), 0.3, 0.7, 0.88, 1.08, x=-1450, y=-500)
    c = mb.mix('MULTIPLY', c, mot, 1.0, x=-850, y=0)
    mv = mb.node('ShaderNodeMapping', -1950, -1900); mv.inputs['Scale'].default_value = (14, 14, 5)
    mb.link(tc, 'Generated', mv, 'Vector')
    nv = mb.node('ShaderNodeTexNoise', -1700, -1900); nv.inputs['Scale'].default_value = 1.0; nv.inputs['Detail'].default_value = 2
    mb.link(mv, 'Vector', nv, 'Vector')
    ridge = mb.math('SUBTRACT', 1.0, mb.math('ABSOLUTE', mb.math('SUBTRACT', mb.math('MULTIPLY', (nv, 'Fac'), 2.0, x=-1500, y=-1900), 1.0, x=-1400, y=-1900), x=-1300, y=-1900), x=-1200, y=-1900)
    vein = mb.mapr(ridge, 0.90, 0.985, 0.0, 1.0, x=-1000, y=-1900)
    vein = mb.math('MULTIPLY', vein, mb.math('SUBTRACT', 1.0, (red, 'Fac'), x=-1000, y=-2000), x=-800, y=-1900)
    c = mb.mix('MIX', c, srgb(120, 118, 128), mb.math('MULTIPLY', vein, 0.30, x=-650, y=-1900), x=-600, y=0)
    fz = mb.node('ShaderNodeTexNoise', -1700, -2200); fz.inputs['Scale'].default_value = 1100; fz.inputs['Detail'].default_value = 1
    mb.link(mp, 'Vector', fz, 'Vector')
    fr = mb.mapr((fz, 'Fac'), 0.64, 0.70, 0.0, 1.0, x=-1450, y=-2200)
    c = mb.mix('MIX', c, srgb(96, 56, 40), mb.math('MULTIPLY', fr, 0.22, x=-1200, y=-2200), x=-400, y=0)

    # pores (voronoi), fine noise, knuckle wrinkles (bands across the finger axis, masked near joints)
    vo = mb.node('ShaderNodeTexVoronoi', -1700, -800, feature='F1')
    vo.inputs['Scale'].default_value = 1100
    mb.link(mp, 'Vector', vo, 'Vector')
    pores = mb.mapr((vo, 'Distance'), 0.0, 0.5, 0.0, 1.0, x=-1450, y=-800)
    nz3 = mb.node('ShaderNodeTexNoise', -1700, -1050)
    nz3.inputs['Scale'].default_value = 650; nz3.inputs['Detail'].default_value = 6
    mb.link(mp, 'Vector', nz3, 'Vector')
    sep = mb.node('ShaderNodeSeparateXYZ', -1700, -1300)
    mb.link(mp, 'Vector', sep, 'Vector')
    wv = mb.node('ShaderNodeTexWave', -1450, -1300, wave_type='BANDS', bands_direction='Z', wave_profile='SIN')
    wv.inputs['Scale'].default_value = 400; wv.inputs['Distortion'].default_value = 3.5
    wv.inputs['Detail'].default_value = 2; wv.inputs['Detail Scale'].default_value = 3
    mb.link(mp, 'Vector', wv, 'Vector')
    # knuckle mask: gaussian bumps at the joint heights (MCP/PIP/DIP of the four fingers)
    mask = None
    for z in (-0.093, -0.14, -0.168):
        g = mb.math('ABSOLUTE', mb.math('SUBTRACT', (sep, 'Z'), z, x=-1200, y=-1300))
        m = mb.mapr(g, 0.0, 0.011, 1.0, 0.0, x=-1000, y=-1300)
        mask = m if mask is None else mb.math('MAXIMUM', mask, m, x=-800, y=-1300)
    wr = mb.math('MULTIPLY', (wv, 'Fac'), mask, x=-600, y=-1300)
    vl = mb.node('ShaderNodeTexVoronoi', -1700, -1600, feature='DISTANCE_TO_EDGE')
    vl.inputs['Scale'].default_value = 900
    mb.link(mp, 'Vector', vl, 'Vector')
    vlines = mb.mapr((vl, 'Distance'), 0.0, 0.09, 1.0, 0.0, x=-1450, y=-1600)
    h1 = mb.math('MULTIPLY', pores, 0.6, x=-1100, y=-800)
    hl = mb.math('MULTIPLY', vlines, 0.10, x=-1100, y=-1650)
    h2 = mb.math('MULTIPLY', (nz3, 'Fac'), 0.5, x=-1100, y=-1050)
    hh = mb.math('ADD', mb.math('ADD', h1, h2, x=-950, y=-900), hl, x=-900, y=-950)
    hh = mb.math('ADD', hh, mb.math('MULTIPLY', wr, 0.45, x=-600, y=-1200), x=-700, y=-1000)
    # extensor tendons on the back of the hand: four ridges from the knuckles converging to the wrist
    zf = mb.mapr((sep, 'Z'), -0.09, 0.02, 0.0, 1.0, x=-1200, y=-2300)
    tend = None
    for xi in (0.052, 0.017, -0.013, -0.047):
        xt = mb.math('ADD', xi, mb.math('MULTIPLY', zf, -0.30 * xi, x=-1000, y=-2300), x=-850, y=-2300)
        dd = mb.math('ABSOLUTE', mb.math('SUBTRACT', (sep, 'X'), xt, x=-700, y=-2300), x=-550, y=-2300)
        rd = mb.mapr(dd, 0.0, 0.0050, 1.0, 0.0, x=-400, y=-2300)
        rd = mb.math('MULTIPLY', rd, rd, x=-250, y=-2300)
        tend = rd if tend is None else mb.math('MAXIMUM', tend, rd, x=-100, y=-2300)
    fade = mb.math('MULTIPLY', mb.mapr((sep, 'Z'), -0.10, -0.082, 0.0, 1.0, x=-400, y=-2450), mb.mapr((sep, 'Z'), 0.0, 0.04, 1.0, 0.0, x=-400, y=-2550), x=-200, y=-2500)
    hh = mb.math('ADD', hh, mb.math('MULTIPLY', mb.math('MULTIPLY', tend, fade, x=0, y=-2400), 1.6, x=100, y=-2400), x=200, y=-1100)
    hh = mb.math('ADD', hh, mb.math('MULTIPLY', vein, 0.8, x=100, y=-2000), x=300, y=-1100)
    bp = mb.node('ShaderNodeBump', 0, -500)
    bp.inputs['Strength'].default_value = 0.55; bp.inputs['Distance'].default_value = 0.0007
    mb.link(hh[0], 0, bp, 'Height')

    p = mb.node('ShaderNodeBsdfPrincipled', 300, 0)
    mb.link(c[0], 2, p, 'Base Color')
    p.inputs['Subsurface Weight'].default_value = 0.2
    p.inputs['Subsurface Radius'].default_value = (1.0, 0.24, 0.10)
    p.inputs['Subsurface Scale'].default_value = 0.0045
    rr = mb.mapr((nz, 'Fac'), 0, 1, 0.40, 0.62, x=-900, y=-250)
    rr = mb.math('SUBTRACT', rr, mb.math('MULTIPLY', pores, 0.06, x=-900, y=-500), x=-700, y=-250)
    mb.link(rr[0], 0, p, 'Roughness')
    p.inputs['Specular IOR Level'].default_value = 0.5
    p.inputs['Sheen Weight'].default_value = 0.35; p.inputs['Sheen Roughness'].default_value = 0.35
    p.inputs['Sheen Tint'].default_value = srgb(235, 190, 160)
    mb.link(bp, 'Normal', p, 'Normal')
    return mb.finish(p)


def nail_mat():
    mb = MB('Nail')
    p = mb.node('ShaderNodeBsdfPrincipled', 0, 0)
    p.inputs['Base Color'].default_value = srgb(222, 160, 150)
    p.inputs['Roughness'].default_value = 0.22
    p.inputs['Subsurface Weight'].default_value = 0.35
    p.inputs['Subsurface Radius'].default_value = (1.0, 0.45, 0.3)
    p.inputs['Subsurface Scale'].default_value = 0.002
    p.inputs['Coat Weight'].default_value = 0.4; p.inputs['Coat Roughness'].default_value = 0.12
    # faint longitudinal ridges
    tc = mb.node('ShaderNodeTexCoord', -700, -300)
    wv = mb.node('ShaderNodeTexWave', -500, -300, wave_type='BANDS', bands_direction='X')
    wv.inputs['Scale'].default_value = 900; wv.inputs['Distortion'].default_value = 1.5
    mb.link(tc, 'Generated', wv, 'Vector')
    bp = mb.node('ShaderNodeBump', -250, -300); bp.inputs['Strength'].default_value = 0.12
    bp.inputs['Distance'].default_value = 0.0002
    mb.link(wv, 'Fac', bp, 'Height'); mb.link(bp, 'Normal', p, 'Normal')
    return mb.finish(p)


def linen_mat():
    mb = MB('Linen_Cuff')
    tc = mb.node('ShaderNodeTexCoord', -1500, 0)
    mp = mb.node('ShaderNodeMapping', -1250, 0)
    mp.inputs['Scale'].default_value = (0.6, 0.6, 0.6)       # generated coords -> weave scale
    mb.link(tc, 'UV', mp, 'Vector')

    def T(kind, cs):
        t = mb.node('ShaderNodeTexImage', -1000, 0, extension='REPEAT')
        im = bpy.data.images.load(tex_path('rough_linen', kind), check_existing=True)
        im.colorspace_settings.name = cs
        t.image = im
        mb.link(mp, 'Vector', t, 'Vector')
        return t
    d, n = T('diff', 'sRGB'), T('nor_gl', 'Non-Color')
    nm = mb.node('ShaderNodeNormalMap', -700, -300); nm.inputs['Strength'].default_value = 2.0
    mb.link(n, 'Color', nm, 'Color')
    bw = mb.node('ShaderNodeRGBToBW', -700, 0); mb.link(d, 'Color', bw, 'Color')
    v = mb.mapr((bw, 'Val'), 0.35, 0.85, 0.78, 1.12, x=-500, y=0)
    cream = srgb(218, 202, 172)
    c = mb.mix('MULTIPLY', cream, v, 1.0, x=-300, y=0)
    ao = mb.node('ShaderNodeAmbientOcclusion', -700, -600); ao.inputs['Distance'].default_value = 0.03; ao.samples = 6
    aoc = mb.mapr((ao, 'AO'), 0, 1, 0.3, 1, x=-500, y=-600)
    c = mb.mix('MULTIPLY', c, (1, 1, 1, 1), 1.0, x=-100, y=0)
    mb.l.new(aoc[0].outputs[0], c[0].inputs[7])
    p = mb.node('ShaderNodeBsdfPrincipled', 200, 0)
    mb.link(c[0], 2, p, 'Base Color')
    p.inputs['Roughness'].default_value = 0.82
    p.inputs['Sheen Weight'].default_value = 0.6; p.inputs['Sheen Roughness'].default_value = 0.4
    p.inputs['Subsurface Weight'].default_value = 0.1; p.inputs['Subsurface Scale'].default_value = 0.002
    mb.link(nm, 'Normal', p, 'Normal')
    return mb.finish(p)


def set_redness(ob):
    me = ob.data
    attr = me.attributes.new('redness', 'FLOAT', 'POINT')
    vals = [0.0] * len(me.vertices)
    for i, v in enumerate(me.vertices):
        r = 0.0
        for nm, (xc, xw, zm, zp, zd, zt) in FINGERS.items():
            if abs(v.co.x - xc) < xw + 0.004:
                if v.co.z < zt + 0.026:                               # fingertip
                    r = max(r, 1.0 - max(0.0, (v.co.z - zt) / 0.026) ** 1.5)
                for zj, k in ((zm, 0.7), (zp, 0.85), (zd, 0.6)):       # knuckles (dorsal side redder)
                    if abs(v.co.z - zj) < 0.013:
                        r = max(r, k * (1 - abs(v.co.z - zj) / 0.013) * (1.0 if v.co.y < 0.004 else 0.55))
        vals[i] = r
    attr.data.foreach_set('value', vals)


def make_nail(name, ao, bone_name, frac, size, ob):
    """Thin ellipsoid on the dorsal side of the distal phalanx, skinned 100% to that bone."""
    b = ao.data.bones[bone_name]
    m = b.matrix_local                      # armature space (== bundle space at rest)
    length = b.length
    ctr = m @ Vector((0, frac * length, 0))
    zax = (m.to_3x3() @ Vector((0, 0, 1))).normalized()     # palm side
    # distance from the bone line to the dorsal surface (ray cast from inside the finger)
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    bvh = BVHTree.FromObject(ob, dg)
    hit = (None,)
    for ax in (zax, Vector((0, 1, 0))):
        for off in (0.004, 0.008, 0.012):
            org = ctr + ax * off            # start inside the finger (bone points sit slightly off-centre)
            hit = bvh.ray_cast(org, -ax, 0.05)
            if hit[0] is not None and hit[3] > 0.0015:
                break
        if hit[0] is not None and hit[3] > 0.0015:
            zax = ax
            break
    best = hit[3] if hit[0] is not None else 0.009
    pos = org - zax * (best - 0.0007)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    mat = Matrix.Translation(pos) @ m.to_3x3().to_4x4()
    bm.transform(mat)
    ob_n = mesh_obj(name, bm, ob.users_collection[0], smooth=True)
    vg = ob_n.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(ob_n.data.vertices))), 1.0, 'REPLACE')
    md = ob_n.modifiers.new('Armature', 'ARMATURE'); md.object = ao
    ob_n.parent = ao
    ob_n.data.materials.append(bpy.data.materials.get('Nail') or nail_mat())
    return ob_n


def cotton_mat(name, stitch=False):
    """Cream cotton/linen. UV-mapped (u around the arm, v along it) so seams/stitching can be drawn."""
    mb = MB(name)
    tc = mb.node('ShaderNodeTexCoord', -1700, 0)
    mp = mb.node('ShaderNodeMapping', -1450, 0)
    mp.inputs['Scale'].default_value = (0.9, 1.4, 1.0) if not stitch else (0.9, 0.3, 1.0)
    mb.link(tc, 'UV', mp, 'Vector')

    def T(kind, cs):
        t = mb.node('ShaderNodeTexImage', -1200, 0, extension='REPEAT')
        im = bpy.data.images.load(tex_path('rough_linen', kind), check_existing=True)
        im.colorspace_settings.name = cs
        t.image = im
        mb.link(mp, 'Vector', t, 'Vector')
        return t
    d, n = T('diff', 'sRGB'), T('nor_gl', 'Non-Color')
    nm = mb.node('ShaderNodeNormalMap', -900, -300); nm.inputs['Strength'].default_value = 1.6
    mb.link(n, 'Color', nm, 'Color')
    bw = mb.node('ShaderNodeRGBToBW', -900, 0); mb.link(d, 'Color', bw, 'Color')
    v = mb.mapr((bw, 'Val'), 0.35, 0.85, 0.8, 1.1, x=-700, y=0)
    c = mb.mix('MULTIPLY', srgb(214, 200, 172), v, 1.0, x=-500, y=0)
    ao = mb.node('ShaderNodeAmbientOcclusion', -900, -600); ao.inputs['Distance'].default_value = 0.025; ao.samples = 6
    aoc = mb.mapr((ao, 'AO'), 0, 1, 0.35, 1, x=-700, y=-600)
    c = mb.mix('MULTIPLY', c, (1, 1, 1, 1), 1.0, x=-300, y=0)
    mb.l.new(aoc[0].outputs[0], c[0].inputs[7])
    nrm = (nm, 'Normal')
    if stitch:
        sp = mb.node('ShaderNodeSeparateXYZ', -1450, -400); mb.link(tc, 'UV', sp, 'Vector')
        # two rows of topstitching near the band edges, dashed around the arm
        dist = mb.math('MINIMUM', mb.math('ABSOLUTE', mb.math('SUBTRACT', (sp, 'Y'), 0.058, x=-1250, y=-400), x=-1100, y=-400),
                       mb.math('ABSOLUTE', mb.math('SUBTRACT', (sp, 'Y'), 0.942, x=-1250, y=-500), x=-1100, y=-500), x=-950, y=-450)
        line = mb.mapr(dist, 0.0, 0.010, 1.0, 0.0, x=-800, y=-450)
        dash = mb.mapr(mb.math('SINE', mb.math('MULTIPLY', (sp, 'X'), 2 * math.pi * 90, x=-1100, y=-600), x=-950, y=-600), -0.2, 0.2, 0.0, 1.0, x=-800, y=-600)
        st = mb.math('MULTIPLY', line, dash, x=-600, y=-500)
        edge = mb.mapr(mb.math('MINIMUM', (sp, 'Y'), mb.math('SUBTRACT', 1.0, (sp, 'Y'), x=-1100, y=-700), x=-950, y=-700), 0.0, 0.02, 1.0, 0.0, x=-800, y=-700)
        bp = mb.node('ShaderNodeBump', -400, -450); bp.inputs['Strength'].default_value = 0.8; bp.inputs['Distance'].default_value = 0.0006
        mb.link(mb.math('ADD', st, mb.math('MULTIPLY', edge, 0.5, x=-600, y=-700), x=-500, y=-600)[0], 0, bp, 'Height')
        mb.link(nm, 'Normal', bp, 'Normal')
        nrm = (bp, 'Normal')
        c = mb.mix('MULTIPLY', c, (0.80, 0.76, 0.70, 1), mb.math('MULTIPLY', st, 0.5, x=-300, y=-500), x=-120, y=0)
    p = mb.node('ShaderNodeBsdfPrincipled', 200, 0)
    mb.link(c[0], 2, p, 'Base Color')
    p.inputs['Roughness'].default_value = 0.78
    p.inputs['Sheen Weight'].default_value = 0.5; p.inputs['Sheen Roughness'].default_value = 0.4
    p.inputs['Subsurface Weight'].default_value = 0.08; p.inputs['Subsurface Scale'].default_value = 0.002
    mb.link(nrm[0], nrm[1], p, 'Normal')
    return mb.finish(p)


def button_mat(hole=False):
    mb = MB('ButtonHole' if hole else 'Button')
    p = mb.node('ShaderNodeBsdfPrincipled', 0, 0)
    p.inputs['Base Color'].default_value = srgb(30, 26, 22) if hole else srgb(222, 214, 196)
    p.inputs['Roughness'].default_value = 0.5 if hole else 0.28
    p.inputs['Coat Weight'].default_value = 0.0 if hole else 0.3
    return mb.finish(p)


def forearm_ellipse(ob, z):
    pts = [v.co for v in ob.data.vertices if abs(v.co.z - z) < 0.006]
    xs = [p.x for p in pts]; ys = [p.y for p in pts]
    return ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, (max(xs) - min(xs)) / 2, (max(ys) - min(ys)) / 2)


def _skin_to_forearm(ob, ao):
    vg = ob.vertex_groups.new(name='forearm')
    vg.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')
    md = ob.modifiers.new('Armature', 'ARMATURE'); md.object = ao
    ob.parent = ao


def make_cuff(ao, hand_ob, coll):
    """Shirt cuff: stitched barrel cuff band with an overlapping flap and a button, plus a gathered sleeve.
    All parts are 100% weighted to the forearm bone."""
    zb0, zb1 = 0.058, 0.118
    e0, e1 = forearm_ellipse(hand_ob, zb0), forearm_ellipse(hand_ob, zb1)
    clear = 0.0030

    def ell(z):
        t = (z - zb0) / (zb1 - zb0)
        return tuple(e0[i] * (1 - t) + e1[i] * t for i in range(4))
    nu = 96
    phi_b = -math.pi / 2                      # button / flap on the dorsal (-Y) side, faces the camera
    parts = []

    def ring_mesh(name, z_lo, z_hi, nz, radius_fn, fold_fn=None):
        bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
        grid = []
        for k in range(nz + 1):
            t = k / nz; z = z_lo + (z_hi - z_lo) * t
            row = []
            for i in range(nu):
                a = 2 * math.pi * i / nu
                cx, cy, ax, ay = radius_fn(z, t)
                f = fold_fn(a, t) if fold_fn else 0.0
                row.append(bm.verts.new((cx + (ax + f) * math.cos(a), cy + (ay + f) * math.sin(a), z)))
            grid.append(row)
        for k in range(nz):
            for i in range(nu):
                quad = (grid[k][i], grid[k][(i + 1) % nu], grid[k + 1][(i + 1) % nu], grid[k + 1][i])
                f = bm.faces.new(quad)
                us = (i / nu, (i + 1) / nu, (i + 1) / nu, i / nu)
                vs = (k / nz, k / nz, (k + 1) / nz, (k + 1) / nz)
                for lp, u, v in zip(f.loops, us, vs):
                    lp[uvl].uv = (u, v)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return mesh_obj(name, bm, coll, smooth=True)

    def finish(ob, mat, thick):
        _skin_to_forearm(ob, ao)
        sol = ob.modifiers.new('Solidify', 'SOLIDIFY'); sol.thickness = thick; sol.offset = 1
        add_bevel(ob, 0.0006, 2, 50)
        ob.data.materials.append(mat)
        parts.append(ob)

    # cuff band
    def band_r(z, t):
        cx, cy, ax, ay = ell(z)
        return (cx, cy, ax + clear, ay + clear)
    finish(ring_mesh('Cuff_Band', zb0, zb1, 6, band_r), cotton_mat('Cuff_Cotton', stitch=True), 0.0030)
    # overlap flap that carries the button
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    span = 0.34; na, nz = 14, 6
    grid = []
    for k in range(nz + 1):
        z = zb0 + (zb1 - zb0) * k / nz
        cx, cy, ax, ay = ell(z)
        row = []
        for i in range(na + 1):
            a = phi_b - span / 2 + span * i / na
            off = clear + 0.0034 + 0.0010 * math.sin(math.pi * i / na)
            row.append(bm.verts.new((cx + (ax + off) * math.cos(a), cy + (ay + off) * math.sin(a), z)))
        grid.append(row)
    for k in range(nz):
        for i in range(na):
            f = bm.faces.new((grid[k][i], grid[k][i + 1], grid[k + 1][i + 1], grid[k + 1][i]))
            for lp in f.loops:
                lp[uvl].uv = (0.0, 0.5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    finish(mesh_obj('Cuff_Flap', bm, coll, smooth=True), cotton_mat('Cuff_Cotton_Flap', stitch=False), 0.0028)
    # button + four thread holes
    zc = (zb0 + zb1) / 2
    cx, cy, ax, ay = ell(zc)
    off = clear + 0.0034 + 0.0010 + 0.0025
    pos = Vector((cx + (ax + off) * math.cos(phi_b), cy + (ay + off) * math.sin(phi_b), zc))
    nrm = Vector((math.cos(phi_b) / max(ax, 1e-4), math.sin(phi_b) / max(ay, 1e-4), 0)).normalized()
    rotm = nrm.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bm = bmesh.new()
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=0.0058, radius2=0.0058, depth=0.0016)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(pos) @ rotm, verts=res['verts'])
    btn = mesh_obj('Cuff_Button', bm, coll, smooth=True)
    add_bevel(btn, 0.0004, 2, 60)
    _skin_to_forearm(btn, ao)
    btn.data.materials.append(button_mat()); parts.append(btn)
    bm = bmesh.new()
    for dx in (-0.0017, 0.0017):
        for dy in (-0.0017, 0.0017):
            res = bmesh.ops.create_cone(bm, cap_ends=True, segments=10, radius1=0.0006, radius2=0.0006, depth=0.0006)
            loc = pos + rotm.to_3x3() @ Vector((dx, dy, 0.0008))
            bmesh.ops.transform(bm, matrix=Matrix.Translation(loc) @ rotm, verts=res['verts'])
    holes = mesh_obj('Cuff_ButtonHoles', bm, coll, smooth=True)
    _skin_to_forearm(holes, ao)
    holes.data.materials.append(button_mat(True)); parts.append(holes)
    # gathered sleeve above the cuff
    top = ell(zb1)

    def sleeve_r(z, t):
        cx, cy, ax, ay = top
        grow = 0.005 * min(1.0, t * 5) + 0.012 * t
        return (cx, cy, ax + clear + 0.002 + grow, ay + clear + 0.002 + grow * 0.95)

    def sleeve_fold(a, t):
        pleat = 0.0009 * (1 - t) ** 1.3 * math.sin(18 * a)
        big = 0.0030 * min(1.0, t * 3) * (math.sin(5 * a + 3 * t + 1.3) + 0.5 * math.sin(9 * a - 4 * t))
        return pleat + big
    finish(ring_mesh('Cuff_Sleeve', zb1 - 0.006, zb1 + 0.34, 34, sleeve_r, sleeve_fold), cotton_mat('Sleeve_Cotton'), 0.0016)
    return parts


def pose_rig(ao):
    bpy.context.view_layer.objects.active = ao
    bpy.ops.object.mode_set(mode='POSE')
    for name, rot in POSE.items():
        pb = ao.pose.bones[name]
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = Euler((math.radians(rot.get('x', 0)), math.radians(rot.get('y', 0)),
                                   math.radians(rot.get('z', 0))), 'XYZ')
    bpy.ops.object.mode_set(mode='OBJECT')


def placement_matrix(wrist, forearm_dir, roll_deg, scale):
    """Armature world matrix: bundle +Z (forearm) -> elbow direction, then roll about that axis."""
    zc = Vector(forearm_dir).normalized()
    yc = Vector((0, 1, 0))
    xc = yc.cross(zc).normalized()
    R = Matrix(((xc.x, yc.x, zc.x), (xc.y, yc.y, zc.y), (xc.z, yc.z, zc.z))).to_4x4()
    return Matrix.Translation(wrist) @ R @ Matrix.Rotation(math.radians(roll_deg), 4, 'Z') @ Matrix.Scale(scale, 4)


def build_hand(coll):
    ob = load_hand_mesh(coll)
    ao = build_armature(ob, coll)
    set_redness(ob)
    ob.data.materials.clear()
    xs = [v.co.x for v in ob.data.vertices]; ys = [v.co.y for v in ob.data.vertices]; zs = [v.co.z for v in ob.data.vertices]
    bbmin = (min(xs), min(ys), min(zs)); dims = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    ob.data.materials.append(skin_mat(bbmin, dims))
    weights_auto(ob, ao)
    # Subsurf before Armature: the physics solver skins the subdivided rest mesh and gets the evaluated shape exactly
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_move_to_index(modifier='Subsurf', index=0)
    nails = []
    nail_size = {'index': (0.0050, 0.0072, 0.0011), 'middle': (0.0052, 0.0074, 0.0011),
                 'ring': (0.0048, 0.0068, 0.0011), 'pinky': (0.0040, 0.0055, 0.0010)}
    for nm, sz in nail_size.items():
        nails.append(make_nail('Nail_' + nm, ao, nm + '.03', 0.50, sz, ob))
    nails.append(make_nail('Nail_thumb', ao, 'thumb.03', 0.50, (0.0062, 0.0085, 0.0012), ob))
    cuff = make_cuff(ao, ob, coll)
    # world placement: forearm axis (+Z bundle) -> elbow direction
    ao.matrix_world = placement_matrix(WRIST_WORLD, FOREARM_DIR, ROLL, HAND_SCALE)
    ob.parent = ao
    if not os.environ.get('NOPOSE'):
        pose_rig(ao)
    return {'mesh': ob, 'rig': ao, 'nails': nails, 'cuff': cuff}
