"""V2 room: the far fireplace (stone surround, firebox, logs, 3 emissive flames, embers, mantel with candles and a clock),
the wall behind it, the floor, and all lights. The fireplace faces the camera axis (the GIF shows it nearly frontal) and
sits ~3.3 m away, so it ends up as the heavily blurred glow on the left."""
import sys, os, math, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bpy, bmesh
from mathutils import Vector, Matrix
from b_common import box_bm, mesh_obj, add_bevel, MB, srgb
import v2_cfg as C
from v2_mats import stone_mat, plain_mat, flame_mat, wood_mat

FIRE_DEPTH = 2.6          # m along the optical axis to the firebox plane
FIRE_PX = (62, 302)       # where the centre of the firebox floor lands in the 640x360 frame
FLICKER = []              # (node/obj, kind) collected for the animation module


def cam_basis():
    th = math.radians(C.CAM['theta'])
    c0 = Vector(C.CAM['loc'])
    a = Vector((-math.cos(th), math.sin(th), 0.0))
    r = Vector((math.sin(th), math.cos(th), 0.0))
    return c0, a, r


def px_to_world(px, py, depth):
    c0, a, r = cam_basis()
    f_px = C.CAM['lens'] / 36.0 * 640.0
    ppm = f_px / depth
    y_h = 180.0 + C.CAM['shift_y'] * 640.0
    return c0 + a * depth + r * ((px - 320.0) / ppm) + Vector((0, 0, (y_h - py) / ppm))


def aim(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()


def teardrop(name, coll, h, w, seed, seg=18, rings=16):
    """Flame blob: lathe profile (round belly, pointed tip), object-space z = 0..h, with some organic wobble."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    ph = [rnd.uniform(0, 6.28) for _ in range(3)]
    verts = []
    for i in range(rings + 1):
        t = i / rings
        prof = math.sin(math.pi * t ** 0.92) ** 0.62 * (1 - 0.10 * t)
        ring = []
        for j in range(seg):
            ang = 2 * math.pi * j / seg
            wob = 1 + 0.14 * math.sin(ang * 2 + ph[0] + t * 5) + 0.08 * math.sin(ang * 3 + ph[1] - t * 7)
            rad = 0.5 * w * prof * wob
            ring.append(bm.verts.new((rad * math.cos(ang) + 0.04 * w * math.sin(t * 6 + ph[2]) * t, rad * math.sin(ang), h * t)))
        verts.append(ring)
    for i in range(rings):
        for j in range(seg):
            bm.faces.new((verts[i][j], verts[i][(j + 1) % seg], verts[i + 1][(j + 1) % seg], verts[i + 1][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh_obj(name, bm, coll, smooth=True)


def cyl_obj(name, coll, p0, p1, r, mat, seg=14, taper=1.0):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r * taper, depth=d.length)
    for v in bm.verts:
        v.co.z += d.length / 2
    ob = mesh_obj(name, bm, coll, smooth=True)
    ob.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    ob.location = p0
    ob.data.materials.append(mat)
    return ob


def build_room(coll, light_coll):
    c0, a, r = cam_basis()
    P = px_to_world(FIRE_PX[0], FIRE_PX[1], FIRE_DEPTH)
    psi = 90.0 - C.CAM['theta']
    rig = bpy.data.objects.new('FireplaceRig', None)
    coll.objects.link(rig)
    rig.location = P
    rig.rotation_euler = (0, 0, math.radians(psi))

    stone = stone_mat('v2_stone', tint=(0.55, 0.43, 0.34), scale=0.5, sat=0.25, value=0.8, tex_amt=0.35)
    plaster = stone_mat('v2_plaster', tint=(0.31, 0.21, 0.14), scale=0.35, sat=0.1, value=0.7, rough=0.95, tex_amt=0.15)
    stone_dim = stone_mat('v2_stone_dim', tint=(0.30, 0.21, 0.15), scale=0.5, sat=0.25, value=0.8, tex_amt=0.35)
    dark_stone = stone_mat('v2_dark_stone', tint=(0.045, 0.032, 0.026), scale=0.5, sat=0.2, value=0.7, tex_amt=0.3)
    hearth = stone_mat('v2_hearth', tint=(0.22, 0.14, 0.09), scale=0.5, sat=0.2, value=0.8, tex_amt=0.3)
    soot = plain_mat('v2_soot', (0.12, 0.05, 0.028), rough=0.95)
    iron = plain_mat('v2_iron', (0.05, 0.05, 0.055), rough=0.5, metallic=0.9)
    brass = plain_mat('v2_brass', (0.62, 0.42, 0.16), rough=0.3, metallic=1.0)
    wax = plain_mat('v2_wax', (0.30, 0.22, 0.14), rough=0.6)
    floor_m = wood_mat('v2_floor', tint=(0.40, 0.27, 0.18), seed=12, scale=0.6, value=0.45, rough=(0.45, 0.7), coat=0.1)

    def rbox(name, x0, x1, y0, y1, z0, z1, mat, bevel=0.006):
        bm = box_bm(x1 - x0, y1 - y0, z1 - z0, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        ob = mesh_obj(name, bm, coll, smooth=False)
        ob.data.materials.append(mat)
        if bevel:
            add_bevel(ob, bevel, 2, 35)
        ob.parent = rig
        return ob

    OW, OH, OD = 0.40, 0.62, 0.45     # half width, height, depth of the firebox opening
    # wall (four pieces around the opening) and chimney breast
    rbox('Wall_L', -4.0, -OW, 0.0, 0.25, -1.4, 3.6, plaster, 0)
    rbox('Wall_R', OW, 4.0, 0.0, 0.25, -1.4, 3.6, plaster, 0)
    rbox('Wall_T', -OW, OW, 0.0, 0.25, OH, 3.6, plaster, 0)
    rbox('Wall_B', -OW, OW, 0.0, 0.25, -1.4, 0.0, plaster, 0)
    # stone surround, lintel and mantel
    rbox('Surr_L', -OW - 0.08, -OW, -0.10, 0.0, 0.0, OH, dark_stone, 0.005)
    rbox('Surr_R', OW, OW + 0.08, -0.10, 0.0, 0.0, OH, dark_stone, 0.005)
    rbox('Lintel', -OW - 0.08, OW + 0.08, -0.10, 0.0, OH, OH + 0.08, dark_stone, 0.005)
    rbox('Pilaster', OW + 0.08, OW + 0.50, -0.14, 0.0, 0.0, OH + 0.24, stone_dim, 0.006)
    rbox('Mantel', -0.82, 0.82, -0.22, 0.03, OH + 0.08, OH + 0.24, wood_mat('v2_mantel', tint=(0.40, 0.22, 0.12), seed=4, scale=0.8, value=0.30, tex_amt=0.3, coat=0.0, rough=(0.6, 0.8)), 0.006)
    # hearth + floor
    rbox('Hearth', -1.0, 1.0, -0.65, 0.0, -0.08, 0.0, hearth, 0.01)
    rbox('Floor', -6.0, 6.0, -6.0, 0.3, -0.45, -0.28, floor_m, 0)
    # firebox interior (dark sooty)
    rbox('FB_back', -OW - 0.05, OW + 0.05, OD, OD + 0.05, 0.0, OH, soot, 0)
    rbox('FB_L', -OW - 0.05, -OW, 0.0, OD, 0.0, OH, soot, 0)
    rbox('FB_R', OW, OW + 0.05, 0.0, OD, 0.0, OH, soot, 0)
    rbox('FB_top', -OW - 0.05, OW + 0.05, 0.0, OD + 0.05, OH, OH + 0.05, soot, 0)
    rbox('FB_floor', -OW - 0.05, OW + 0.05, 0.0, OD + 0.05, -0.05, 0.0, soot, 0)
    # iron grate
    for k in (-0.30, -0.15, 0.0, 0.15, 0.30):
        cyl_obj('Grate_%d' % int(k * 100), coll, (k, 0.06, 0.03), (k, 0.44, 0.03), 0.008, iron).parent = rig

    # logs: charred bark with glowing cracks
    def log_mat(seed):
        mb = MB('v2_log_%d' % seed)
        tc = mb.node('ShaderNodeTexCoord', -900, 0)
        nz = mb.node('ShaderNodeTexNoise', -650, 0); nz.inputs['Scale'].default_value = 28; nz.inputs['Detail'].default_value = 6
        mb.link(tc, 'Object', nz, 'Vector')
        cr = mb.node('ShaderNodeValToRGB', -400, 0)
        cr.color_ramp.elements[0].position = 0.5; cr.color_ramp.elements[0].color = (1.0, 0.30, 0.05, 1)
        cr.color_ramp.elements[1].position = 0.64; cr.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1)
        mb.link(nz, 'Fac', cr, 'Fac')
        p = mb.node('ShaderNodeBsdfPrincipled', 0, 0)
        p.inputs['Base Color'].default_value = (0.025, 0.018, 0.014, 1); p.inputs['Roughness'].default_value = 0.9
        mb.link(cr, 'Color', p, 'Emission Color'); p.inputs['Emission Strength'].default_value = 0.30
        return mb.finish(p)
    LOGS = [((-0.22, 0.20, 0.07), (0.20, 0.26, 0.07), 0.070), ((-0.20, 0.30, 0.07), (0.22, 0.14, 0.09), 0.062),
            ((-0.15, 0.17, 0.18), (0.17, 0.24, 0.20), 0.055)]
    for i, (p0, p1, rr) in enumerate(LOGS):
        cyl_obj('Log_%d' % i, coll, p0, p1, rr, log_mat(i), seg=14, taper=0.93).parent = rig
    # ember bed
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.22, v.co.y * 0.11, v.co.z * 0.03))
    ember = mesh_obj('Embers', bm, coll, smooth=True)
    ember.location = (0, 0.22, 0.03)
    ember.parent = rig
    ember.data.materials.append(plain_mat('v2_ember', (0.2, 0.04, 0.01), rough=0.9, emit=((1.0, 0.22, 0.03), 0.30)))

    # flames (emissive teardrops, three tongues like the GIF) + sway data
    flames = []
    specs = [('Flame_C', (0.00, 0.22, 0.07), 0.38, 0.26, 1), ('Flame_L', (-0.21, 0.20, 0.06), 0.22, 0.15, 2),
             ('Flame_R', (0.22, 0.21, 0.06), 0.19, 0.14, 3), ('Flame_B', (0.08, 0.15, 0.05), 0.12, 0.12, 4)]
    for nm, pos, h, w, sd in specs:
        f = teardrop(nm, coll, h, w, sd)
        m, st_node = flame_mat(nm + '_mat', strength=5.0, h=h)
        f.data.materials.append(m)
        f.location = pos
        f.parent = rig
        flames.append((f, st_node, sd))
    # candlesticks on the mantel (taper candles + brass holders), tiny emissive flames
    candles = []
    zm = OH + 0.24
    for i, (x, hh) in enumerate(((0.27, 0.36), (0.36, 0.40), (0.45, 0.32))):
        cyl_obj('CandleHolder_%d' % i, coll, (x, -0.08, zm), (x, -0.08, zm + 0.05), 0.026, brass, taper=0.55).parent = rig
        cyl_obj('Candle_%d' % i, coll, (x, -0.08, zm + 0.05), (x, -0.08, zm + 0.05 + hh), 0.011, wax).parent = rig
        fl = teardrop('CandleFlame_%d' % i, coll, 0.05, 0.024, 20 + i, seg=10, rings=8)
        m, st_node = flame_mat('CandleFlame_%d_mat' % i, strength=300.0, h=0.05)
        fl.data.materials.append(m)
        fl.location = (x, -0.08, zm + 0.05 + hh + 0.004)
        fl.parent = rig
        pl = bpy.data.lights.new('CandleLight_%d' % i, 'POINT'); pl.energy = 0.8; pl.color = (1.0, 0.62, 0.28); pl.shadow_soft_size = 0.012
        plo = bpy.data.objects.new('CandleLight_%d' % i, pl); light_coll.objects.link(plo)
        plo.location = (x, -0.10, zm + 0.05 + hh + 0.02); plo.parent = rig
        candles.append((fl, st_node, i, plo))
    # mantel clock (round, creamy face, brass rim)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=36, radius1=0.105, radius2=0.105, depth=0.05)
    clock = mesh_obj('Clock', bm, coll, smooth=True)
    clock.rotation_euler = (math.radians(90), 0, 0)
    clock.location = (0.0, -0.05, zm + 0.13)
    clock.parent = rig
    clock.data.materials.append(plain_mat('v2_clockface', (0.22, 0.17, 0.12), rough=0.5, metallic=0.0))
    # rim: a slightly bigger brass disc behind the face
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=36, radius1=0.122, radius2=0.122, depth=0.045)
    rim = mesh_obj('ClockRim', bm, coll, smooth=True)
    rim.rotation_euler = (math.radians(90), 0, 0)
    rim.location = (0.0, -0.03, zm + 0.13)
    rim.parent = rig
    rim.data.materials.append(brass)
    # a framed picture / mirror shape above the mantel for the pale blur in the upper left

    # ---------------- fireplace lights
    def area(name, loc_local, tgt_local, size_x, size_y, power, col):
        ld = bpy.data.lights.new(name, 'AREA'); ld.shape = 'RECTANGLE'; ld.size = size_x; ld.size_y = size_y
        ld.energy = power; ld.color = col
        ob = bpy.data.objects.new(name, ld); light_coll.objects.link(ob)
        ob.parent = rig
        ob.location = loc_local
        d = Vector(tgt_local) - Vector(loc_local)
        ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        return ob, ld
    fire_in = area('Fire_Glow', (0.0, 0.30, 0.34), (0.0, -1.5, 0.30), 0.55, 0.30, 24, (1.0, 0.42, 0.14))
    fire_pt = bpy.data.lights.new('Fire_Core', 'POINT'); fire_pt.energy = 9; fire_pt.color = (1.0, 0.52, 0.2); fire_pt.shadow_soft_size = 0.08
    fpo = bpy.data.objects.new('Fire_Core', fire_pt); light_coll.objects.link(fpo)
    fpo.parent = rig; fpo.location = (0.0, 0.12, 0.38)
    area('Fire_Back', (0.0, 0.20, 0.30), (0.0, OD + 0.05, 0.30), 0.45, 0.30, 8, (1.0, 0.42, 0.12))
    wash = area('Wall_Wash', (-0.3, -1.4, 1.5), (-0.2, 0.0, 0.9), 2.2, 1.6, 9, (1.0, 0.66, 0.38))
    return dict(rig=rig, flames=flames, candles=candles, fire_in=fire_in, fire_pt=fpo, wash=wash)


def build_lights(light_coll):
    sc = bpy.context.scene
    w = bpy.data.worlds.new('World'); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (0.045, 0.026, 0.014, 1)
    bg.inputs['Strength'].default_value = 0.08

    def area(name, loc, tgt, sx, sy, power, col):
        ld = bpy.data.lights.new(name, 'AREA'); ld.shape = 'RECTANGLE'; ld.size = sx; ld.size_y = sy
        ld.energy = power; ld.color = col
        ob = bpy.data.objects.new(name, ld); light_coll.objects.link(ob)
        ob.location = loc; aim(ob, tgt)
        return ob
    out = {}
    # soft warm key from above and in front of the shelf (lights board tops, spines, gives the front-edge glints)
    out['key'] = area('Key_Top', (0.30, -0.70, 0.95), (0.03, 0.02, 0.12), 1.6, 1.0, 16, (1.0, 0.66, 0.38))
    # low warm fill from the camera side so the spines never drop to black
    out['fill'] = area('Fill_Cam', (0.95, -1.10, 0.20), (0.05, 0.0, 0.17), 1.4, 1.0, 5, (1.0, 0.58, 0.32))
    # faint warm kick from the fire side that rims the far books
    out['kick'] = area('Kick_Fire', (-0.75, -0.80, -0.25), (0.00, 0.00, 0.35), 1.6, 1.2, 14, (1.0, 0.46, 0.16))
    out['lowfill'] = area('Low_Fill', (0.45, -0.95, -0.42), (-0.10, 0.10, -0.30), 1.0, 0.6, 10, (1.0, 0.55, 0.28))
    return out
