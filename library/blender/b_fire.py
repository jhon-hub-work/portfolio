"""Fireplace: brick firebox + stone hearth, iron grate, charred logs with glowing cracks, coal bed, real Mantaflow
fire + smoke (fire_sim.py bakes it, this file shades it), streak sparks and the lights the fire throws.

Env knobs for tuning (all optional): FIRE_GAIN FIRE_POW FIRE_RAMP FIRE_TLO FIRE_THI FIRE_DENS FIRE_FDENS FIRE_SPARK
FIRE_STREAK FIRE_FLICKER, plus FIRE_BAKE=1 to bake the sim (see fire_sim.py)."""
import bpy, bmesh, math, os, random, json
import numpy as np
from mathutils import Vector, Matrix, noise
from b_common import *
from b_shelf import wood_mat
import fire_sim

FC = Vector((0.0, 0.0, 0.0))     # fire centre in FireRig-local units (rig is scaled by FIRE_SCALE)
HEARTH_Z = 0.0
FIRE_SCALE = 0.66
# Wall / fireplace plane: perpendicular to the camera axis, 3.0 m from the camera (fitted to the master)
CAM_POS = Vector((-0.75, -1.0, 0.322))
CAM_YAW = -34.0
WALL_DEPTH = 3.0
LAST_KEY = 240                   # lights and sparks are keyed for frames 1..LAST_KEY

LIGHT_JSON = os.environ.get('FIRE_LIGHT_JSON') or os.path.join(BLEND_DIR, 'fire_light.json')   # per-frame flame stats, written by fire_sim.export_light_curve
_E = os.environ.get
GAIN = float(_E('FIRE_GAIN', 60.0))          # emission strength at flame = 1 (per metre of flame)
POW = float(_E('FIRE_POW', 2.6))             # how steeply emission rises with the flame value
RAMP_SCALE = float(_E('FIRE_RAMP', 1.0))     # flame value that counts as "full"
T_LO, T_HI = float(_E('FIRE_TLO', 850)), float(_E('FIRE_THI', 2100))   # kelvin at the flame tips / core
DENS_MULT = float(_E('FIRE_DENS', 25.0))      # smoke density multiplier
FLAME_DENS = float(_E('FIRE_FDENS', 0.15))   # soot inside the flame itself
SOOT = float(_E('FIRE_SOOT', 30.0))          # smoke density made in the upper flame (per metre, at flame = 1)
SPARK_GAIN = float(_E('FIRE_SPARK', 60))
STREAK = float(_E('FIRE_STREAK', 1.5))       # spark streak length in frames of travel
FIRE_FLICKER = float(_E('FIRE_FLICKER', 0.4))
DETAIL_SIZE = float(_E('FIRE_DSIZE', 0.02))   # metres: size of the licks the render-time noise cuts into the flame
STRETCH = float(_E('FIRE_STRETCH', 2.5))      # licks are this much taller than wide
TOP_FADE = float(_E('FIRE_TOPFADE', 0.55))   # flame strength left at the top of the domain (1 = no burn-out)
DETAIL_STR = float(_E('FIRE_DSTR', 0.6))     # 0 = smooth sim flame, 1 = fully broken up
LPOW = float(_E('FIRE_LPOW', 0.2))         # power of the lights inside the flames (x their base watts)
GLOW = float(_E('FIRE_GLOW', 4.0))           # emissive char cracks on the logs


def wall_point(xl, dl, z):
    a = math.radians(CAM_YAW)
    right = Vector((math.cos(a), math.sin(a), 0))
    fwd = Vector((-math.sin(a), math.cos(a), 0))
    p = CAM_POS + fwd * (WALL_DEPTH + dl) + right * xl
    return Vector((p.x, p.y, z))


def brick_mat(name, value=0.5, soot=0.0, scale=1 / 2.5, sat=1.0):
    mb = MB(name)
    tc = mb.node('ShaderNodeTexCoord', -1500, 0)
    mp = mb.node('ShaderNodeMapping', -1250, 0); mp.inputs['Scale'].default_value = (scale,) * 3
    mb.link(tc, 'Object', mp, 'Vector')

    def T(kind, cs):
        t = mb.node('ShaderNodeTexImage', -1000, 0)
        im = bpy.data.images.load(tex_path('castle_brick_07', kind), check_existing=True)
        im.colorspace_settings.name = cs
        t.image = im; t.projection = 'BOX'; t.projection_blend = 0.2
        mb.link(mp, 'Vector', t, 'Vector')
        return t
    d, r, n = T('diff', 'sRGB'), T('rough', 'Non-Color'), T('nor_gl', 'Non-Color')
    nm = mb.node('ShaderNodeNormalMap', -700, -300); mb.link(n, 'Color', nm, 'Color')
    sep = mb.node('ShaderNodeSeparateXYZ', -1000, -500); mb.link(tc, 'Object', sep, 'Vector')
    # soot: darkens toward the middle of the firebox and higher up
    sootm = mb.mapr((sep, 'Z'), -0.5, 0.6, 0.0, 1.0, x=-800, y=-500)
    hs = mb.node('ShaderNodeHueSaturation', -800, 100); hs.inputs['Saturation'].default_value = sat
    mb.link(d, 'Color', hs, 'Color')
    col = mb.mix('MULTIPLY', (hs, 'Color'), (value, value * 0.9, value * 0.85, 1), 1.0, x=-500, y=0)
    col = mb.mix('MIX', col, (0.012, 0.010, 0.009, 1), soot, x=-300, y=0)
    p = mb.node('ShaderNodeBsdfPrincipled', 0, 0)
    mb.link(col[0], 2, p, 'Base Color'); mb.link(r, 'Color', p, 'Roughness'); mb.link(nm, 'Normal', p, 'Normal')
    return mb.finish(p)


def iron_mat():
    mb = MB('Iron')
    p = mb.node('ShaderNodeBsdfPrincipled', 0, 0)
    p.inputs['Base Color'].default_value = (0.035, 0.034, 0.036, 1)
    p.inputs['Metallic'].default_value = 0.85; p.inputs['Roughness'].default_value = 0.5
    tc = mb.node('ShaderNodeTexCoord', -800, 0)
    nz = mb.node('ShaderNodeTexNoise', -600, 0); nz.inputs['Scale'].default_value = 60; nz.inputs['Detail'].default_value = 6
    mb.link(tc, 'Object', nz, 'Vector')
    rr = mb.mapr((nz, 'Fac'), 0.3, 0.7, 0.35, 0.8, x=-350, y=0)
    mb.link(rr[0], 0, p, 'Roughness')
    return mb.finish(p)


def pulse_value(mb, x, y, expr):
    """A Value node whose number breathes with the frame (simple driver expression, no scripting needed)."""
    v = mb.node('ShaderNodeValue', x, y)
    drv = v.outputs[0].driver_add('default_value').driver
    drv.type = 'SCRIPTED'
    drv.expression = expr
    return (v, 0)


def glow_ramp(mb, x, y):
    ramp = mb.node('ShaderNodeValToRGB', x, y)
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0; cr.elements[0].color = (0.45, 0.02, 0.0, 1)
    e1 = cr.elements.new(0.5); e1.color = (1.0, 0.16, 0.01, 1)
    cr.elements[-1].position = 1.0; cr.elements[-1].color = (1.0, 0.42, 0.06, 1)
    return ramp


def log_mat(name, seed):
    mb = MB(name)
    tc = mb.node('ShaderNodeTexCoord', -1800, 0)
    mp = mb.node('ShaderNodeMapping', -1550, 0); mp.inputs['Scale'].default_value = (1.4, 1.4, 1.4)
    mp.inputs['Location'].default_value = (seed * 0.3, 0, 0)
    mb.link(tc, 'Object', mp, 'Vector')

    def T(kind, cs):
        t = mb.node('ShaderNodeTexImage', -1250, 0)
        im = bpy.data.images.load(tex_path('bark_brown_02', kind), check_existing=True)
        im.colorspace_settings.name = cs
        t.image = im; t.projection = 'BOX'; t.projection_blend = 0.3
        mb.link(mp, 'Vector', t, 'Vector')
        return t
    d, r, n = T('diff', 'sRGB'), T('rough', 'Non-Color'), T('nor_gl', 'Non-Color')
    nm = mb.node('ShaderNodeNormalMap', -950, -300); nm.inputs['Strength'].default_value = 1.5
    mb.link(n, 'Color', nm, 'Color')
    # charring: noise decides where bark is burnt black; the thin cracks between the charred plates glow
    nz = mb.node('ShaderNodeTexNoise', -1250, -500); nz.inputs['Scale'].default_value = 9; nz.inputs['Detail'].default_value = 7
    mb.link(tc, 'Object', nz, 'Vector')
    char = mb.mapr((nz, 'Fac'), 0.26, 0.40, 0.0, 1.0, x=-950, y=-500)
    # wobble the crack pattern with a second noise so the plates are irregular, not hexagons
    wb = mb.node('ShaderNodeTexNoise', -1650, -800); wb.inputs['Scale'].default_value = 7; wb.inputs['Detail'].default_value = 2
    mb.link(tc, 'Object', wb, 'Vector')
    v1 = mb.node('ShaderNodeVectorMath', -1450, -800, operation='SUBTRACT'); mb.link(wb, 'Color', v1, 0); v1.inputs[1].default_value = (0.5, 0.5, 0.5)
    v2 = mb.node('ShaderNodeVectorMath', -1450, -950, operation='MULTIPLY_ADD'); mb.link(v1, 'Vector', v2, 0)
    v2.inputs[1].default_value = (0.07, 0.07, 0.07); mb.link(tc, 'Object', v2, 2)
    vo = mb.node('ShaderNodeTexVoronoi', -1250, -800, feature='DISTANCE_TO_EDGE'); vo.inputs['Scale'].default_value = 34 + seed * 3
    mb.link(v2, 'Vector', vo, 'Vector')
    crack = mb.mapr((vo, 'Distance'), 0.0, 0.016, 1.0, 0.0, x=-950, y=-800)
    deep = mb.mapr((vo, 'Distance'), 0.0, 0.05, 0.0, 1.0, x=-950, y=-950)        # 0 in the cracks: bump them in
    nz2 = mb.node('ShaderNodeTexNoise', -1250, -1100); nz2.inputs['Scale'].default_value = 7; nz2.inputs['Detail'].default_value = 4
    mb.link(tc, 'Object', nz2, 'Vector')
    heat = mb.mapr((nz2, 'Fac'), 0.44, 0.64, 0.0, 1.0, x=-950, y=-1100)
    # upward-facing surfaces are the hot ones (the flames sit on top of the logs)
    geo = mb.node('ShaderNodeNewGeometry', -1250, -1400)
    sp = mb.node('ShaderNodeSeparateXYZ', -1050, -1400); mb.link(geo, 'Normal', sp, 'Vector')
    up = mb.mapr((sp, 'Z'), -0.15, 0.9, 0.25, 1.0, x=-850, y=-1400)
    pulse = pulse_value(mb, -850, -1550, '0.8+0.2*sin(frame*0.11+%.2f)+0.1*sin(frame*0.29+%.2f)' % (seed * 1.7, seed * 0.6))
    glow = mb.math('MULTIPLY', mb.math('MULTIPLY', mb.math('MULTIPLY', crack, char, x=-700, y=-800), heat, x=-550, y=-900),
                   mb.math('MULTIPLY', up, pulse, x=-550, y=-1450), x=-400, y=-1000)
    brown = mb.mix('MULTIPLY', (d, 'Color'), (0.065, 0.055, 0.045, 1), 1.0, x=-700, y=0)
    col = mb.mix('MIX', brown, (0.006, 0.005, 0.005, 1), char, x=-450, y=0)
    # grey ash dusting on charred upper surfaces
    ashm = mb.math('MULTIPLY', mb.math('MULTIPLY', char, up, x=-700, y=-1200), mb.mapr((nz2, 'Fac'), 0.5, 0.7, 0.0, 0.3, x=-700, y=-1250), x=-500, y=-1250)
    col = mb.mix('MIX', col, (0.14, 0.135, 0.13, 1), ashm, x=-300, y=0)
    p = mb.node('ShaderNodeBsdfPrincipled', 0, 0)
    mb.link(col[0], 2, p, 'Base Color')
    rr = mb.mapr((r, 'Color'), 0, 1, 0.6, 1.0, x=-700, y=-250)
    mb.link(rr[0], 0, p, 'Roughness')
    bp = mb.node('ShaderNodeBump', -300, -300); bp.inputs['Strength'].default_value = 0.5; bp.inputs['Distance'].default_value = 0.01
    mb.link(deep[0], 0, bp, 'Height'); mb.link(nm, 'Normal', bp, 'Normal')
    mb.link(bp, 'Normal', p, 'Normal')
    ramp = glow_ramp(mb, -300, -900)
    mb.link(glow[0], 0, ramp, 'Fac')
    mb.link(ramp, 'Color', p, 'Emission Color')
    mb.link(mb.math('MULTIPLY', glow, GLOW, x=-150, y=-1000)[0], 0, p, 'Emission Strength')
    return mb.finish(p)


def ember_mat():
    """Coal bed: dark ash crust in lumps, bright crevices, hot patches that drift, a slow pulse."""
    mb = MB('Embers')
    tc = mb.node('ShaderNodeTexCoord', -1300, 0)
    wb = mb.node('ShaderNodeTexNoise', -1300, -400); wb.inputs['Scale'].default_value = 6; wb.inputs['Detail'].default_value = 2
    mb.link(tc, 'Object', wb, 'Vector')
    v1 = mb.node('ShaderNodeVectorMath', -1100, -400, operation='SUBTRACT'); mb.link(wb, 'Color', v1, 0); v1.inputs[1].default_value = (0.5, 0.5, 0.5)
    v2 = mb.node('ShaderNodeVectorMath', -900, -400, operation='MULTIPLY_ADD'); mb.link(v1, 'Vector', v2, 0)
    v2.inputs[1].default_value = (0.09, 0.09, 0.09); mb.link(tc, 'Object', v2, 2)
    vo = mb.node('ShaderNodeTexVoronoi', -700, 0, feature='DISTANCE_TO_EDGE'); vo.inputs['Scale'].default_value = 30
    mb.link(v2, 'Vector', vo, 'Vector')
    nz = mb.node('ShaderNodeTexNoise', -700, -250); nz.inputs['Scale'].default_value = 5; nz.inputs['Detail'].default_value = 4
    mb.link(tc, 'Object', nz, 'Vector')
    hot = mb.mapr((nz, 'Fac'), 0.42, 0.62, 0.0, 1.0, x=-450, y=-250)
    gap = mb.mapr((vo, 'Distance'), 0.0, 0.04, 1.0, 0.0, x=-450, y=0)
    dome = mb.mapr((vo, 'Distance'), 0.0, 0.14, 0.0, 1.0, x=-450, y=-120)
    pulse = pulse_value(mb, -450, -450, '0.8+0.2*sin(frame*0.045+1.0)+0.08*sin(frame*0.31)')
    # glow in the crevices, plus a dull red wash where a patch is hot
    em = mb.math('ADD', mb.math('MULTIPLY', gap, hot, x=-250, y=-50),
                 mb.math('MULTIPLY', mb.math('MULTIPLY', hot, hot, x=-250, y=-300), 0.25, x=-100, y=-300), x=-50, y=-150)
    em = mb.math('MULTIPLY', em, pulse, x=100, y=-150)
    ramp = glow_ramp(mb, 250, -150)
    mb.link(em[0], 0, ramp, 'Fac')
    p = mb.node('ShaderNodeBsdfPrincipled', 700, 0)
    p.inputs['Base Color'].default_value = (0.03, 0.027, 0.025, 1); p.inputs['Roughness'].default_value = 0.92
    bp = mb.node('ShaderNodeBump', 450, -400); bp.inputs['Strength'].default_value = 1.2; bp.inputs['Distance'].default_value = 0.01
    mb.link(dome[0], 0, bp, 'Height'); mb.link(bp, 'Normal', p, 'Normal')
    mb.link(ramp, 'Color', p, 'Emission Color')
    mb.link(mb.math('MULTIPLY', em, 8.0, x=450, y=-250)[0], 0, p, 'Emission Strength')
    return mb.finish(p)


def cyl(bm, p0, p1, r, seg=12):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=d.length)
    rot = d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation((p0 + p1) / 2) @ rot, verts=res['verts'])


def build_grate(coll):
    bm = bmesh.new()
    z0 = HEARTH_Z + 0.055
    xs = (FC.x - 0.30, FC.x + 0.30)
    for i in range(7):
        y = FC.y - 0.20 + i * 0.4 / 6
        cyl(bm, (xs[0], y, z0), (xs[1], y, z0), 0.0075)
    for x in (xs[0] + 0.02, FC.x, xs[1] - 0.02):
        cyl(bm, (x, FC.y - 0.21, z0 - 0.012), (x, FC.y + 0.21, z0 - 0.012), 0.0065)
    for x in xs:
        for y in (FC.y - 0.21, FC.y + 0.21):
            cyl(bm, (x, y, HEARTH_Z), (x, y, z0 + 0.19), 0.011)
            res = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.02)
            bmesh.ops.translate(bm, vec=(x, y, z0 + 0.205), verts=res['verts'])
    for y in (FC.y - 0.21, FC.y + 0.21):
        cyl(bm, (xs[0], y, z0 + 0.17), (xs[1], y, z0 + 0.17), 0.007)
        cyl(bm, (xs[0], y, z0 + 0.09), (xs[1], y, z0 + 0.09), 0.006)
    for x in xs:
        cyl(bm, (x, FC.y - 0.21, z0 + 0.17), (x, FC.y + 0.21, z0 + 0.17), 0.007)
    # front bars of the cage
    for k in range(9):
        x = xs[0] + 0.03 + k * (xs[1] - xs[0] - 0.06) / 8
        cyl(bm, (x, FC.y - 0.21, z0), (x, FC.y - 0.21, z0 + 0.17), 0.0055)
    ob = mesh_obj('Grate', bm, coll, smooth=True)
    ob.data.materials.append(iron_mat())
    return ob


def build_log(coll, name, p, r, length, rot, seed):
    rng = random.Random(seed)
    bm = bmesh.new()
    seg_u, seg_v = 28, 36
    verts = []
    for j in range(seg_v + 1):
        t = j / seg_v
        row = []
        for i in range(seg_u):
            a = 2 * math.pi * i / seg_u
            n1 = noise.noise(Vector((math.cos(a) * 3 + seed, math.sin(a) * 3, t * 4)))
            n2 = noise.noise(Vector((math.cos(a) * 9 + seed * 3, math.sin(a) * 9, t * 11)))
            rr = r * (1 + 0.09 * n1 + 0.04 * n2)
            if j in (0, seg_v):
                rr *= 0.97
            row.append(bm.verts.new(((t - 0.5) * length, rr * math.cos(a), rr * math.sin(a))))
        verts.append(row)
    for j in range(seg_v):
        for i in range(seg_u):
            bm.faces.new((verts[j][i], verts[j][(i + 1) % seg_u], verts[j + 1][(i + 1) % seg_u], verts[j + 1][i]))
    bm.faces.new(verts[0][::-1]); bm.faces.new(verts[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_obj(name, bm, coll, smooth=True)
    ob.location = p
    ob.rotation_euler = rot
    ob.data.materials.append(log_mat(name + '_mat', seed))
    return ob


def build_embers(coll):
    """Coal bed: a lumpy mound under the logs, plus loose glowing pebbles on top."""
    rng = random.Random(3)
    bm = bmesh.new()
    nx, ny = 56, 38
    grid = [[bm.verts.new((FC.x + (i / (nx - 1) - 0.5) * 0.62, FC.y + (j / (ny - 1) - 0.5) * 0.40, 0)) for j in range(ny)] for i in range(nx)]
    for i in range(nx):
        for j in range(ny):
            u, v = i / (nx - 1) * 2 - 1, j / (ny - 1) * 2 - 1
            mound = max(0.0, 1 - (u * u) ** 2 - (v * v) ** 1.5)
            lump = 0.5 + 0.5 * noise.noise(Vector((u * 5 + 3, v * 5, 0.7)))
            grid[i][j].co.z = HEARTH_Z + 0.03 + 0.045 * mound * (0.4 + lump) + 0.008 * noise.noise(Vector((u * 24, v * 24, 2.0)))
    for i in range(nx - 1):
        for j in range(ny - 1):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    for i in range(80):
        r = rng.uniform(0.012, 0.03)
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
        for v in res['verts']:
            v.co.z *= 0.55
            v.co *= 1 + 0.35 * noise.noise(v.co * 90 + Vector((i, 0, 0)))
        pos = Vector((FC.x + rng.uniform(-0.28, 0.28), FC.y + rng.uniform(-0.18, 0.18),
                      HEARTH_Z + 0.04 + rng.uniform(0, 0.05) * (1 - abs(rng.uniform(-1, 1)))))
        bmesh.ops.translate(bm, vec=pos, verts=res['verts'])
    ob = mesh_obj('Embers', bm, coll, smooth=True)
    ob.data.materials.append(ember_mat())
    return ob


# ---------------------------------------------------------------- flame brightness curve, shared by every fire light
_CURVE = {}


def flame_curve():
    """Zero-mean, unit-spread flicker per frame ({frame: z}). The slow part is the flame brightness measured from the
    baked sim (fire_light.json, written by fire_sim.export_light_curve), so the lights follow the real fire; a fast
    layered-sine flutter rides on top (the sim only has 24 samples a second of a fire that flickers faster)."""
    if not _CURVE:
        frames = list(range(1, LAST_KEY + 1))
        z = lambda xs: [(v - sum(xs) / len(xs)) / ((sum((w - sum(xs) / len(xs)) ** 2 for w in xs) / len(xs)) ** 0.5 or 1.0) for v in xs]
        fast = z([0.5 * math.sin(f * 0.83 + 2.2) + 0.3 * math.sin(f * 1.9 + 3.7) + 0.2 * math.sin(f * 2.7 + 0.4) for f in frames])
        slow = z([math.sin(f * 0.31 + 1.3) + 0.5 * math.sin(f * 0.13) for f in frames])
        if os.path.exists(LIGHT_JSON):
            d = json.load(open(LIGHT_JSON))
            by = dict(zip(d['frames'], d['mass']))
            if all(f in by for f in frames):
                raw = [by[f] for f in frames]
                slow = z([sum(raw[max(0, i - 1):i + 2]) / len(raw[max(0, i - 1):i + 2]) for i in range(len(raw))])
        _CURVE.update(zip(frames, z([0.8 * s_ + 0.5 * f_ for s_, f_ in zip(slow, fast)])))
    return _CURVE


def key_series(idb, path, index, frames, values, linear=False):
    """Write one F-curve in one go (numpy) instead of thousands of keyframe_insert calls."""
    ad = idb.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(idb.name + '_fire')
    fc = ad.action.fcurve_ensure_for_datablock(idb, path, index=max(index, 0))
    n = len(frames)
    fc.keyframe_points.add(n)
    co = np.empty(2 * n, dtype=np.float32)
    co[0::2] = frames; co[1::2] = values
    fc.keyframe_points.foreach_set('co', co)
    if linear:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    fc.update()


def flicker_driver(owner, prop, base, amount, seed=0, index=-1):
    """Fire flicker: keys owner.prop to base * (1 + amount * flame curve). Every light uses the same curve, so the
    whole room breathes with the flames (name kept: b_light imports it)."""
    cur = flame_curve()
    fr = sorted(cur)
    vals = [base * max(0.05, 1 + amount * max(-1.0, min(1.0, cur[f] / 2.0))) for f in fr]
    key_series(owner, prop, max(index, 0), fr, vals)


# ---------------------------------------------------------------- flames: Principled Volume on the Mantaflow grids
def fire_volume_mat(dims):
    """dims: the domain's world size in metres (x, y, z)."""
    mb = MB('Fire_Volume')
    fl0 = mb.node('ShaderNodeAttribute', -1700, 100, attribute_name='flame')
    de = mb.node('ShaderNodeAttribute', -1200, -250, attribute_name='density')
    pv = mb.node('ShaderNodeVolumePrincipled', 400, 0)
    pv.inputs['Color'].default_value = (0.045, 0.036, 0.030, 1)      # smoke: dark grey-brown
    pv.inputs['Absorption Color'].default_value = (0.5, 0.42, 0.36, 1)
    # render-time detail: a 4D noise that rises with the flames breaks the smooth sim flame into licks and wisps
    tc = mb.node('ShaderNodeTexCoord', -1900, 450)
    mp = mb.node('ShaderNodeMapping', -1700, 450)
    mp.inputs['Scale'].default_value = (dims[0] / DETAIL_SIZE, dims[1] / DETAIL_SIZE, dims[2] / (DETAIL_SIZE * STRETCH))
    drv = mp.inputs['Location'].driver_add('default_value', 2).driver
    drv.type = 'SCRIPTED'; drv.expression = '-frame*%.3f' % (0.021 / (DETAIL_SIZE * STRETCH))
    mb.link(tc, 'Object', mp, 'Vector')
    wv = pulse_value(mb, -1700, 650, 'frame*0.07')
    nz = mb.node('ShaderNodeTexNoise', -1500, 450, noise_dimensions='4D'); nz.inputs['Detail'].default_value = 3
    mb.link(mp, 'Vector', nz, 'Vector'); mb.link(wv[0], 0, nz, 'W')
    breakup = mb.mapr((nz, 'Fac'), 0.30, 0.68, 1.0 - DETAIL_STR, 1.0 + 0.5 * DETAIL_STR, x=-1300, y=450)
    # flames burn out with height: bright yellow base, orange middle, dim red licks at the top
    sg = mb.node('ShaderNodeSeparateXYZ', -1700, 850); mb.link(tc, 'Generated', sg, 'Vector')
    hfade = mb.mapr((sg, 'Z'), 0.30, 0.95, 1.0, TOP_FADE, x=-1500, y=850)
    fb = mb.math('MULTIPLY', (fl0, 'Fac'), breakup, x=-1100, y=250)
    fl = mb.math('MULTIPLY', fb, hfade, x=-950, y=150)
    topmask = mb.mapr((sg, 'Z'), 0.40, 1.0, 0.0, 1.0, x=-1500, y=1000)
    # kelvin follows the flame value: tips ~1150 K (deep red-orange), core ~1900 K (yellow-orange)
    temp = mb.mapr(fl, 0.0, 1.0, T_LO, T_HI, x=-900, y=250)
    bb = mb.node('ShaderNodeBlackbody', -650, 250)
    mb.link(temp[0], temp[1], bb, 'Temperature')
    mb.link(bb, 'Color', pv, 'Emission Color')
    # emission per unit length rises steeply with the flame: thin tips stay dim, the core glows
    fn = mb.math('MULTIPLY', fl, RAMP_SCALE, x=-900, y=0)
    pw = mb.math('POWER', fn, POW, x=-700, y=0)
    st = mb.math('MULTIPLY', pw, GAIN, x=-500, y=0)
    mb.link(st[0], st[1], pv, 'Emission Strength')
    # smoke density from the density grid, a little extra where flames burn (soot)
    # soot: dark smoke forms in the upper flame, so the tips fade into smoke instead of ending in a sharp orange edge
    soot = mb.math('MULTIPLY', mb.math('MULTIPLY', fb, topmask, x=-900, y=-550), SOOT, x=-700, y=-550)
    dn = mb.math('ADD', mb.math('ADD', mb.math('MULTIPLY', (de, 'Fac'), DENS_MULT, x=-700, y=-250),
                                mb.math('MULTIPLY', fl, FLAME_DENS, x=-700, y=-400), x=-500, y=-300), soot, x=-350, y=-350)
    mb.link(dn[0], dn[1], pv, 'Density')
    mb.link(pv, 0, mb.out, 'Volume')
    for k, v in (('volume_sampling', 'MULTIPLE_IMPORTANCE'), ('volume_interpolation', 'CUBIC'), ('volume_step_rate', 1.0)):
        try:
            setattr(mb.m.cycles, k, v)
        except Exception as e:
            print('FIRE volume setting', k, e)
    return mb.m


# ---------------------------------------------------------------- sparks: glowing streaks that rise, cool and fade
def build_sparks(coll, n=40, seed=11):
    """Each spark is a thin ellipsoid keyed per frame: path, orientation along its velocity (the streak is its own
    motion blur), size envelope and colour (yellow-white -> orange -> dark red). Lifetimes are random and looped."""
    rng = random.Random(seed)
    mat = MB('Spark')
    oi = mat.node('ShaderNodeObjectInfo', -400, 0)
    em = mat.node('ShaderNodeEmission', 0, 0)
    em.inputs['Strength'].default_value = SPARK_GAIN
    mat.link(oi, 'Color', em, 'Color')
    mat.finish(em)
    frames = np.arange(1, LAST_KEY + 1)
    out = []
    for i in range(n):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        ob = mesh_obj('Spark_%d' % i, bm, coll, smooth=False)
        ob.data.materials.append(mat.m)
        ob.visible_shadow = False
        ob.rotation_mode = 'QUATERNION'
        life = rng.uniform(26, 60)
        off = rng.uniform(0, life)
        a = rng.uniform(0.0010, 0.0020)
        x0 = FC.x + rng.uniform(-0.24, 0.24); y0 = FC.y + rng.uniform(-0.12, 0.10); z0 = HEARTH_Z + rng.uniform(0.16, 0.34)
        vx, vy, vz = rng.uniform(-0.002, 0.003), rng.uniform(-0.001, 0.001), rng.uniform(0.0075, 0.014)   # rig units per frame
        wob, ph = rng.uniform(0.012, 0.035), rng.uniform(0, 6.28)
        hot = rng.uniform(0.7, 1.0)

        def pos(age):                        # age in frames, 0..life
            t = age / life
            s = t * (1 - 0.35 * t) * life
            return Vector((x0 + vx * s + wob * math.sin(t * 9 + ph), y0 + vy * s + wob * math.cos(t * 9 + ph),
                           z0 + vz * s + wob * 0.3 * math.sin(t * 9 + ph)))
        chans = {k: [] for k in ('loc', 'rot', 'scl', 'col')}
        for f in frames:
            age = (f + off) % life
            t = age / life
            vel = pos(min(age + 0.5, life)) - pos(max(age - 0.5, 0.0))       # rig units per frame
            q = (vel if vel.length > 1e-9 else Vector((0, 0, 1))).to_track_quat('Z', 'Y')
            env = max(0.0, math.sin(math.pi * t)) ** 0.6
            half = max(a, vel.length * 0.5 * STREAK) * env
            chans['loc'].append(pos(age)); chans['rot'].append(q); chans['scl'].append((a * env, a * env, half))
            c = (1.0, 0.42 - 0.25 * t, 0.07 - 0.06 * t * hot) if t < 0.5 else (1.0 - 0.6 * (t - 0.5), 0.25 - 0.2 * (t - 0.5), 0.03)
            fade = max(0.0, 1.0 - t ** 2.2) * hot
            chans['col'].append((c[0] * fade, c[1] * fade, c[2] * fade, 1.0))
        for k, path, dim in (('loc', 'location', 3), ('rot', 'rotation_quaternion', 4), ('scl', 'scale', 3), ('col', 'color', 4)):
            arr = np.array([tuple(v) for v in chans[k]], dtype=np.float32)
            for ax in range(dim):
                key_series(ob, path, ax, frames, arr[:, ax], linear=True)
        out.append(ob)
    return out


# ---------------------------------------------------------------- lights inside the fire
def build_fire_lights(light_coll, rig):
    """Warm points inside the flames. Strength follows the flame brightness; position sways with the flame centroid."""
    cur = flame_curve()
    fr = sorted(cur)
    cent = None
    if os.path.exists(LIGHT_JSON):
        d = json.load(open(LIGHT_JSON))
        by = dict(zip(d['frames'], d['centroid']))
        if all(f in by for f in fr):
            cent = np.array([by[f] for f in fr], dtype=np.float32)
    for nm, pos, pw, rad, col in (('FireL_A', (FC.x, FC.y - 0.12, HEARTH_Z + 0.30), 30, 0.07, (1.0, 0.42, 0.10)),
                                  ('FireL_B', (FC.x - 0.10, FC.y + 0.10, HEARTH_Z + 0.50), 18, 0.09, (1.0, 0.5, 0.15)),
                                  ('FireL_C', (FC.x + 0.1, FC.y - 0.2, HEARTH_Z + 0.12), 8, 0.05, (1.0, 0.3, 0.06))):
        pw *= LPOW
        ld = bpy.data.lights.new(nm, 'POINT'); ld.energy = pw; ld.shadow_soft_size = rad; ld.color = col
        lo = bpy.data.objects.new(nm, ld); light_coll.objects.link(lo); lo.location = pos
        lo.parent = rig
        flicker_driver(ld, 'energy', pw, FIRE_FLICKER)
        if cent is not None:
            for ax, base in enumerate(pos):
                key_series(lo, 'location', ax, fr, base + 0.5 * (cent[:, ax] - cent[:, ax].mean()))


def make_rig(name, loc, yaw_deg, scale, coll):
    e = bpy.data.objects.new(name, None)
    coll.objects.link(e)
    e.location = loc
    e.rotation_euler = (0, 0, math.radians(yaw_deg))
    e.scale = (scale, scale, scale)
    return e


def build_fire(coll, light_coll):
    out = {}
    wall_rig = make_rig('WallRig', wall_point(0, 0, 0), CAM_YAW, 1.0, coll)
    fire_rig = make_rig('FireRig', wall_point(-0.77, 0.0, -0.57), CAM_YAW, FIRE_SCALE, coll)
    stone = brick_mat('Stone', 0.62, sat=0.35)
    inner = brick_mat('Stone_Sooted', 0.30, soot=0.55, sat=0.5)
    hearth_m = brick_mat('Hearth', 0.40, sat=0.45)
    wood = wood_mat('wood_wall', tint=(0.50, 0.40, 0.33), rot=(0, 0, 0), scale=1.6, value=0.7, wear=0.8, glow=0.0)
    dark_wood = wood_mat('wood_beam', tint=(0.50, 0.36, 0.27), rot=(0, 0, 0), scale=1.2, value=0.55, wear=0.9, glow=0.0)

    def blk(name, x0, x1, d0, d1, z0, z1, mat, bevel=0.006, rig=wall_rig):
        bm = box_bm(x1 - x0, d1 - d0, z1 - z0, ((x0 + x1) / 2, (d0 + d1) / 2, (z0 + z1) / 2))
        ob = mesh_obj(name, bm, coll, smooth=False)
        ob.data.materials.append(mat)
        add_bevel(ob, bevel, 2, 40)
        ob.parent = rig
        return ob

    # plank wall above the fireplace: horizontal boards, X brace, square block (master, upper left)
    z = -0.075
    for k in range(6):
        out['plank%d' % k] = blk('WallPlank_%d' % k, -1.6, -0.40, 0.12, 0.17, z, z + 0.105, wood, 0.004)
        z += 0.109
    for sgn in (1, -1):
        bm = box_bm(0.40, 0.04, 0.045, (0, 0, 0))
        br = mesh_obj('WallBrace_%d' % sgn, bm, coll, smooth=False)
        br.data.materials.append(dark_wood); add_bevel(br, 0.003, 2, 40)
        br.parent = wall_rig
        br.location = (-0.754, 0.07, 0.19)
        br.rotation_euler = (0, math.radians(26 * sgn), 0)
    out['block'] = blk('WallBlock', -0.804, -0.704, 0.02, 0.12, 0.055, 0.155, dark_wood, 0.006)
    # mantel / lintel
    out['mantel'] = blk('Mantel', -1.6, -0.40, -0.06, 0.20, -0.175, -0.08, dark_wood, 0.008)
    # firebox: sooted back, pale stone jamb (right), hearth slab
    out['back'] = blk('FireBack', -1.6, -0.50, 0.30, 0.38, -0.60, -0.175, inner, 0.002)
    out['jamb'] = blk('FireJamb', -0.655, -0.575, -0.02, 0.38, -0.62, -0.175, stone, 0.006)
    out['hearth'] = blk('Hearth', -1.6, -0.50, -0.30, 0.38, -0.66, -0.55, hearth_m, 0.01)
    # fire itself (rig-local coordinates)
    def child(ob):
        ob.parent = fire_rig
        return ob
    out['grate'] = child(build_grate(coll))
    logs = [child(build_log(coll, 'Log1', (FC.x + 0.00, FC.y - 0.09, HEARTH_Z + 0.135), 0.062, 0.56, (0, 0, math.radians(2)), 1)),
            child(build_log(coll, 'Log2', (FC.x - 0.03, FC.y + 0.09, HEARTH_Z + 0.13), 0.058, 0.52, (0, 0, math.radians(-4)), 2)),
            child(build_log(coll, 'Log3', (FC.x + 0.02, FC.y, HEARTH_Z + 0.215), 0.052, 0.50, (0.0, math.radians(7), math.radians(14)), 3))]
    out['logs'] = logs
    out['embers'] = child(build_embers(coll))
    build_fire_lights(light_coll, fire_rig)
    out['sparks'] = [child(c) for c in build_sparks(coll)]
    # Mantaflow fire + smoke: domain over the logs, flow from the log tops, shaded by fire_volume_mat
    dom, flows = fire_sim.build_sim(coll, fire_rig, logs, FIRE_SCALE)
    dom.data.materials.append(fire_volume_mat(dom.scale))
    out['domain'], out['flows'] = dom, flows
    if os.environ.get('FIRE_BAKE'):
        fire_sim.bake(dom, force=os.environ.get('FIRE_BAKE') == 'force')
    if os.environ.get('FIRE_STATS'):        # after a bake: measure the flames so the next scene builds sync the lights
        fire_sim.export_light_curve(dom, fire_rig, LIGHT_JSON)
    return out
