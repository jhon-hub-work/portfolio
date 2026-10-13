"""Bookshelf: dark worn wood, thick uprights, planks, vertical-plank back panel."""
import bpy, bmesh, math
from mathutils import Vector
from b_common import *

# Section layout (metres). x right, y into the shelf, z up. Middle-shelf top surface is z = 0.
UPR_L = (-0.3314, -0.2024)   # left upright x range
UPR_R = (0.86, 1.00)
FRONT_Y, BACK_Y = -0.03, 0.31
MID_Z = (-0.055, 0.0)
UP_Z = (0.322, 0.385)    # upper plank
LOW_Z = (-0.345, -0.305)   # lower plank (top at -0.34)
Z_TOP, Z_BOT = 0.85, -0.70


def wood_mat(name, tint=(0.30, 0.25, 0.23), rot=(0, 0, 0), scale=0.5, value=1.0, wear=0.6, plank_attr=False, grain='x', crack=1.0, glow=0.0):
    mb = MB(name)
    tc = mb.node('ShaderNodeTexCoord', -1600, 0)
    mp = mb.node('ShaderNodeMapping', -1300, 0)
    mp.inputs['Rotation'].default_value = rot
    mp.inputs['Scale'].default_value = (scale, scale, scale)
    mb.link(tc, 'Object', mp, 'Vector')
    if plank_attr:  # per-plank random offset so planks don't repeat grain
        at = mb.node('ShaderNodeAttribute', -1600, -300, attribute_name='plank_id')
        cm = mb.node('ShaderNodeCombineXYZ', -1450, -300)
        mul = mb.node('ShaderNodeMath', -1550, -450, operation='MULTIPLY')
        mb.link(at, 'Fac', mul, 0); mul.inputs[1].default_value = 0.37
        mb.link(mul, 0, cm, 'X'); mb.link(mul, 0, cm, 'Y')
        mb.link(cm, 0, mp, 'Location')

    def T(kind, cs):
        t = mb.node('ShaderNodeTexImage', -1000, 0, extension='REPEAT')
        im = bpy.data.images.load(tex_path('dark_wood', kind), check_existing=True)
        im.colorspace_settings.name = cs
        t.image = im
        t.projection = 'BOX'; t.projection_blend = 0.2
        mb.link(mp, 'Vector', t, 'Vector')
        return t
    d, r, nrm = T('diff', 'sRGB'), T('rough', 'Non-Color'), T('nor_gl', 'Non-Color')
    nm = mb.node('ShaderNodeNormalMap', -600, -300); nm.inputs['Strength'].default_value = 3.4
    mb.link(nrm, 'Color', nm, 'Color')
    bn1 = mb.node('ShaderNodeTexNoise', -1000, -1500); bn1.inputs['Scale'].default_value = 220; bn1.inputs['Detail'].default_value = 5
    mb.link(tc, 'Object', bn1, 'Vector')
    bn2 = mb.node('ShaderNodeTexNoise', -1000, -1700); bn2.inputs['Scale'].default_value = 18; bn2.inputs['Detail'].default_value = 3
    mb.link(tc, 'Object', bn2, 'Vector')
    bh = mb.math('ADD', mb.math('MULTIPLY', (bn1, 'Fac'), 0.6, x=-800, y=-1500), mb.math('MULTIPLY', (bn2, 'Fac'), 0.5, x=-800, y=-1700), x=-600, y=-1600)
    bmp = mb.node('ShaderNodeBump', -400, -1400); bmp.inputs['Strength'].default_value = 0.7; bmp.inputs['Distance'].default_value = 0.002
    # rough-hewn: long cracks and streaks that run with the grain (anisotropic voronoi / noise)
    gm = mb.node('ShaderNodeMapping', -1300, -2100)
    gm.inputs['Scale'].default_value = (3.0, 70.0, 70.0) if grain == 'x' else (70.0, 70.0, 3.0)
    mb.link(tc, 'Object', gm, 'Vector')
    vcr = mb.node('ShaderNodeTexVoronoi', -1000, -2100, feature='DISTANCE_TO_EDGE'); vcr.inputs['Scale'].default_value = 1.6
    mb.link(gm, 'Vector', vcr, 'Vector')
    cracks = mb.mapr((vcr, 'Distance'), 0.0, 0.035, crack, 0.0, x=-800, y=-2100)
    stn = mb.node('ShaderNodeTexNoise', -1000, -2300); stn.inputs['Scale'].default_value = 2.2; stn.inputs['Detail'].default_value = 4
    mb.link(gm, 'Vector', stn, 'Vector')
    streak = mb.mapr((stn, 'Fac'), 0.3, 0.7, 0.55, 1.4, x=-800, y=-2300)
    bh2 = mb.math('ADD', bh, mb.math('MULTIPLY', cracks, -1.4, x=-600, y=-2000), x=-500, y=-1700)
    mb.link(bh2[0], 0, bmp, 'Height'); mb.link(nm, 'Normal', bmp, 'Normal')

    # edge wear via bevel-normal difference
    bv = mb.node('ShaderNodeBevel', -1000, -600); bv.inputs['Radius'].default_value = 0.004; bv.samples = 8
    geo = mb.node('ShaderNodeNewGeometry', -1000, -750)
    dot = mb.node('ShaderNodeVectorMath', -800, -650, operation='DOT_PRODUCT')
    mb.link(bv, 'Normal', dot, 0); mb.link(geo, 'Normal', dot, 1)
    edge = mb.mapr((dot, 'Value'), 0.999, 0.93, 0, wear, x=-600, y=-650)
    # cavity darkening
    ao = mb.node('ShaderNodeAmbientOcclusion', -1000, -900); ao.inputs['Distance'].default_value = 0.04
    ao.samples = 8
    aor = mb.mapr((ao, 'AO'), 0, 1, 0.3, 1.0, x=-800, y=-900)
    hs = mb.node('ShaderNodeHueSaturation', -800, 100)
    hs.inputs['Saturation'].default_value = 0.42; hs.inputs['Value'].default_value = 1.0
    mb.link(d, 'Color', hs, 'Color')

    tn = mb.node('ShaderNodeTexNoise', -1000, -1900); tn.inputs['Scale'].default_value = 3.0; tn.inputs['Detail'].default_value = 6
    mb.link(tc, 'Object', tn, 'Vector')
    tvar = mb.mapr((tn, 'Fac'), 0.3, 0.7, 0.45, 1.35, x=-800, y=-1900)
    col = mb.mix('MULTIPLY', (hs, 'Color'), (*[c * value for c in tint], 1), 1.0, x=-600, y=100)
    col = mb.mix('MULTIPLY', col, (1, 1, 1, 1), 1.0, x=-450, y=100)
    mb.l.new(tvar[0].outputs[0], col[0].inputs[7])
    col = mb.mix('MULTIPLY', col, aor and (aor[0], 0) and None, 1.0, x=-400, y=100)
    mb.l.new(aor[0].outputs[0], col[0].inputs[7])
    col = mb.mix('MIX', col, (0.40 * value, 0.27 * value, 0.17 * value, 1), edge, x=-200, y=100)
    col = mb.mix('MULTIPLY', col, (1, 1, 1, 1), 1.0, x=-150, y=100)
    mb.l.new(streak[0].outputs[0], col[0].inputs[7])
    col = mb.mix('MIX', col, (0.02, 0.012, 0.008, 1), mb.math('MULTIPLY', cracks, 0.85, x=-100, y=-2000), x=-120, y=100)
    gsep = mb.node('ShaderNodeSeparateXYZ', -1000, -1100); mb.link(geo, 'Normal', gsep, 'Vector')
    dust = mb.mapr((gsep, 'Z'), 0.75, 0.98, 0.0, 0.55, x=-800, y=-1100)
    dnz = mb.node('ShaderNodeTexNoise', -1000, -1300); dnz.inputs['Scale'].default_value = 25; dnz.inputs['Detail'].default_value = 6
    mb.link(tc, 'Object', dnz, 'Vector')
    dmod = mb.math('MULTIPLY', dust, mb.mapr((dnz, 'Fac'), 0.35, 0.65, 0.2, 1.0, x=-800, y=-1300), x=-600, y=-1100)
    col = mb.mix('MIX', col, (0.11, 0.095, 0.085, 1), dmod, x=-100, y=100)

    p = mb.node('ShaderNodeBsdfPrincipled', 200, 0)
    mb.link(col[0], 2, p, 'Base Color')
    rr = mb.mapr((r, 'Color'), 0, 1, 0.55, 0.92, x=-600, y=-150)
    mb.link(rr[0], 0, p, 'Roughness')
    mb.link(bmp, 'Normal', p, 'Normal')
    p.inputs['Coat Weight'].default_value = 0.12; p.inputs['Coat Roughness'].default_value = 0.35
    if glow:
        p.inputs['Emission Color'].default_value = (1.0, 0.52, 0.22, 1); p.inputs['Emission Strength'].default_value = glow
    return mb.finish(p)


def build_shelf(coll):
    mats = {
        'upright': wood_mat('wood_upright', tint=(0.56, 0.45, 0.38), rot=(0, math.radians(90), 0), scale=1.4, value=0.80, grain='z'),
        'plank': wood_mat('wood_plank', tint=(0.58, 0.46, 0.38), rot=(0, 0, 0), scale=1.2, value=0.85),
        'back': wood_mat('wood_back', tint=(0.40, 0.31, 0.25), rot=(0, math.radians(90), 0), scale=0.9,
                         value=0.75, wear=0.3, plank_attr=True, grain='z'),
    }
    objs = {}

    def plank(name, x0, x1, y0, y1, z0, z1, mat, bevel=0.004):
        bm = box_bm(x1 - x0, y1 - y0, z1 - z0, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        ob = mesh_obj(name, bm, coll, smooth=False)
        ob.data.materials.append(mat)
        add_bevel(ob, bevel, 3, 35)
        objs[name] = ob
        return ob

    plank('Upright_L', UPR_L[0], UPR_L[1], FRONT_Y, FRONT_Y + 0.012, Z_BOT, Z_TOP, mats['upright'], 0.006)
    plank('Upright_R', UPR_R[0], UPR_R[1], FRONT_Y, BACK_Y, Z_BOT, Z_TOP, mats['upright'], 0.006)
    xa, xb = UPR_L[1], UPR_R[0]
    plank('Shelf_Mid', xa, xb, FRONT_Y + 0.004, BACK_Y, MID_Z[0], MID_Z[1], mats['plank'], 0.003)
    plank('Shelf_Up', xa, xb, FRONT_Y + 0.004, BACK_Y, UP_Z[0], UP_Z[1], mats['plank'], 0.003)
    plank('Shelf_Low', xa, xb, FRONT_Y - 0.17, BACK_Y, LOW_Z[0], LOW_Z[1], mats['plank'], 0.003)
    # shadowed dark backing so gaps in the back panel read black
    plank('Back_Fill', UPR_L[1] - 0.02, UPR_R[1], BACK_Y + 0.010, BACK_Y + 0.02, Z_BOT, Z_TOP,
          mats['back'], 0.001)

    # back panel: vertical planks with real gaps
    bm = bmesh.new()
    pid = bm.verts.layers.float.new('plank_id')
    n = 16
    x_start, x_end = UPR_L[1] - 0.02, UPR_R[1]
    w = (x_end - x_start) / n
    r = rnd(11)
    for i in range(n):
        x0 = x_start + i * w + 0.0015
        x1 = x_start + (i + 1) * w - 0.0015
        vs = {}
        res = bmesh.ops.create_cube(bm, size=1.0)
        for v in res['verts']:
            v.co = Vector((x0 if v.co.x < 0 else x1, BACK_Y if v.co.y < 0 else BACK_Y + 0.010,
                           Z_BOT if v.co.z < 0 else Z_TOP))
            v[pid] = r.random() * 8
    ob = mesh_obj('Back_Planks', bm, coll, smooth=False)
    ob.data.materials.append(mats['back'])
    add_bevel(ob, 0.0015, 2, 35)
    objs['Back_Planks'] = ob
    for k in ('Upright_L', 'Upright_R', 'Shelf_Mid', 'Shelf_Up', 'Shelf_Low', 'Back_Planks'):
        smart_uv(objs[k])
    return objs
