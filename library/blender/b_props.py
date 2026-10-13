"""Set dressing that completes the shot-match with the reference: books lying/leaning on the lower shelf,
books + bowl + vase on the upper shelf, and the plank wall (X brace + block) beside the fireplace."""
import bpy, bmesh, math, random
from mathutils import Vector, Matrix
from b_common import *
from b_books import make_book
from b_shelf import wood_mat, UP_Z, LOW_Z

PALETTE = [((70, 34, 30), (130, 96, 80)), ((44, 46, 64), (104, 106, 124)), ((62, 48, 32), (126, 106, 78)),
           ((38, 60, 54), (96, 116, 104)), ((84, 56, 34), (136, 106, 76)), ((98, 36, 38), (146, 96, 94)),
           ((36, 54, 40), (96, 112, 86))]


def lathe(name, profile, coll, segments=48):
    """Surface of revolution about Z from a list of (radius, z) points."""
    bm = bmesh.new()
    rows = []
    for (r, z) in profile:
        rows.append([bm.verts.new((r * math.cos(2 * math.pi * i / segments), r * math.sin(2 * math.pi * i / segments), z))
                     for i in range(segments)])
    for k in range(len(rows) - 1):
        for i in range(segments):
            bm.faces.new((rows[k][i], rows[k][(i + 1) % segments], rows[k + 1][(i + 1) % segments], rows[k + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_obj(name, bm, coll, smooth=True)
    sol = ob.modifiers.new('Solidify', 'SOLIDIFY'); sol.thickness = 0.004; sol.offset = -1
    return ob


def ceramic_mat(name, col, rough=0.35):
    mb = MB(name)
    p = mb.node('ShaderNodeBsdfPrincipled', 0, 0)
    p.inputs['Base Color'].default_value = srgb(*col)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Coat Weight'].default_value = 0.25
    tc = mb.node('ShaderNodeTexCoord', -700, 0)
    nz = mb.node('ShaderNodeTexNoise', -500, 0); nz.inputs['Scale'].default_value = 25; nz.inputs['Detail'].default_value = 6
    mb.link(tc, 'Object', nz, 'Vector')
    bp = mb.node('ShaderNodeBump', -250, 0); bp.inputs['Strength'].default_value = 0.2; bp.inputs['Distance'].default_value = 0.001
    mb.link(nz, 'Fac', bp, 'Height'); mb.link(bp, 'Normal', p, 'Normal')
    return mb.finish(p)


def flat_book(name, coll, t, h, d, origin, bands, colour, seed, yaw=0.0):
    """Book lying flat: thickness vertical, spine toward +Y (back), fore-edge toward the camera."""
    sh, pg = make_book(name, t, h, d, bands, coll, colour[0], colour[1], seed, None, False, 1.3)
    M = Matrix(((0, 0, -1), (0, 1, 0), (1, 0, 0)))             # local x->+Z, local z->-X, local y->+Y
    M = Matrix.Rotation(math.radians(180 + yaw), 3, 'Z') @ M
    sh.matrix_world = Matrix.Translation(origin) @ M.to_4x4()
    return sh


def wicker_mat():
    mb = MB('Wicker')
    tc = mb.node('ShaderNodeTexCoord', -900, 0)
    mp = mb.node('ShaderNodeMapping', -700, 0); mp.inputs['Scale'].default_value = (1.0, 1.0, 1.0)
    mb.link(tc, 'Object', mp, 'Vector')
    sep = mb.node('ShaderNodeSeparateXYZ', -500, 0); mb.link(mp, 'Vector', sep, 'Vector')
    # basket weave: product of two crossing sine ribs (around the bowl and up it)
    ang = mb.math('MULTIPLY', mb.math('ARCTAN2', (sep, 'Y'), (sep, 'X'), x=-300, y=100), 26.0, x=-150, y=100)
    ribs_a = mb.math('SINE', ang, x=0, y=100)
    ribs_b = mb.math('SINE', mb.math('MULTIPLY', (sep, 'Z'), 520.0, x=-150, y=-100), x=0, y=-100)
    weave = mb.math('MULTIPLY', ribs_a, ribs_b, x=150, y=0)
    wv = mb.mapr(weave, -1, 1, 0.0, 1.0, x=300, y=0)
    c = mb.mix('MULTIPLY', srgb(168, 120, 72), mb.mapr(wv, 0, 1, 0.55, 1.15, x=450, y=-100), 1.0, x=500, y=0)
    p = mb.node('ShaderNodeBsdfPrincipled', 800, 0)
    mb.link(c[0], 2, p, 'Base Color'); p.inputs['Roughness'].default_value = 0.7
    bp = mb.node('ShaderNodeBump', 600, -300); bp.inputs['Strength'].default_value = 0.9; bp.inputs['Distance'].default_value = 0.002
    mb.link(wv[0], 0, bp, 'Height'); mb.link(bp, 'Normal', p, 'Normal')
    return mb.finish(p)


def build_props(coll):
    rng = random.Random(21)
    out = {}
    # ---- lower shelf (as in the master): a stack lying flat at the left (page edges toward camera),
    #      a leaning/lying pile at the right
    z = LOW_Z[1]
    for i in range(5):
        t = rng.uniform(0.04, 0.058); h = rng.uniform(0.22, 0.27); d = rng.uniform(0.19, 0.22)
        bands = sorted(rng.sample([0.1, 0.22, 0.34, 0.46, 0.58, 0.72, 0.84], 4))
        c = [PALETTE[5], PALETTE[3], ((150, 140, 112), (190, 178, 150)), PALETTE[0], PALETTE[4]][i]
        o = Vector((-0.02 + rng.uniform(-0.012, 0.012), d - 0.07 + rng.uniform(-0.01, 0.01), z + t / 2))
        out['LowFlat_%d' % i] = flat_book('LowFlat_%d' % i, coll, t, h, d, o, bands, c, 70 + i, rng.uniform(-4, 4))
        z += t + 0.001
    z = LOW_Z[1]
    for i, (c, yaw) in enumerate(((PALETTE[3], 3), (PALETTE[5], -2), (((150, 140, 112), (190, 178, 150)), 4), (PALETTE[5], -3))):
        t = rng.uniform(0.045, 0.062); h = rng.uniform(0.25, 0.29); d = rng.uniform(0.19, 0.22)
        bands = sorted(rng.sample([0.1, 0.22, 0.34, 0.46, 0.58, 0.72, 0.84], 4))
        o = Vector((0.30 + 0.02 * i, d - 0.06 + rng.uniform(-0.01, 0.01), z + t / 2))
        out['LowPile_%d' % i] = flat_book('LowPile_%d' % i, coll, t, h, d, o, bands, c, 80 + i, yaw)
        z += t + 0.001
    # ---- upper shelf: row of old books and a wicker bowl at the right
    x = 0.02
    top = UP_Z[1]
    for i in range(6):
        t = rng.uniform(0.04, 0.07); h = rng.uniform(0.24, 0.3); d = rng.uniform(0.17, 0.22)
        bands = sorted(rng.sample([0.1, 0.22, 0.34, 0.46, 0.58, 0.72, 0.84], 4))
        c = PALETTE[(i + 3) % len(PALETTE)]
        sh, pg = make_book('Up_%d' % i, t, h, d, bands, coll, c[0], c[1], 90 + i, None, False, 1.3)
        sh.location = (x + t / 2, 0.06, top)
        out['Up_%d' % i] = sh
        x += t + 0.002
    bowl = lathe('Bowl', [(0.0, 0.0), (0.03, 0.0), (0.06, 0.016), (0.082, 0.045), (0.088, 0.062), (0.082, 0.064), (0.074, 0.05),
                          (0.052, 0.024), (0.0, 0.010)], coll)
    bowl.location = (0.44, 0.11, top)
    bowl.data.materials.append(wicker_mat())
    out['bowl'] = bowl
    return out


def build_wall(coll, fc_x, fc_y):
    """Plank wall with an X brace and a centre block, left of the shelf above the fireplace (reference top-left)."""
    mat = wood_mat('wood_wall', tint=(0.26, 0.21, 0.18), rot=(0, 0, 0), scale=1.0, value=0.6, wear=0.5)
    y = fc_y + 0.42
    z0 = 0.36
    for k in range(7):
        zc = z0 + 0.075 * k
        bm = box_bm(2.8, 0.03, 0.072, (fc_x - 0.4, y, zc))
        ob = mesh_obj('WallPlank_%d' % k, bm, coll, smooth=False)
        ob.data.materials.append(mat); add_bevel(ob, 0.003, 2, 40)
    # X brace
    for sgn in (1, -1):
        bm = box_bm(0.5, 0.025, 0.045, (0, 0, 0))
        ob = mesh_obj('WallBrace_%s' % sgn, bm, coll, smooth=False)
        ob.data.materials.append(mat); add_bevel(ob, 0.003, 2, 40)
        ob.location = (fc_x - 0.15, y - 0.03, z0 + 0.26)
        ob.rotation_euler = (0, math.radians(28 * sgn), 0)
    bm = box_bm(0.07, 0.07, 0.07, (0, 0, 0))
    blk = mesh_obj('WallBlock', bm, coll, smooth=False)
    blk.data.materials.append(mat); add_bevel(blk, 0.004, 2, 40)
    blk.location = (fc_x - 0.15, y - 0.06, z0 + 0.26)
    return True
