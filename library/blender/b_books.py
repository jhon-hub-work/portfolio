"""Hero books (modelled from scratch) + background books.

Book local frame: origin bottom-centre of the spine, spine apex on y=0, depth along +y, height +z,
thickness along x. Leather shell = rounded spine with raised bands + two cover boards (solidify+bevel
modifiers kept live). Page block = separate slightly uneven mesh. Foil = mask image -> gold BSDF.
"""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix
from b_common import *
from b_spec import BOOKS, spine_geom

COVER_T = 0.0035
SQUARE = 0.0035
ROW = 0.0015


def bump(z, centers, hw=0.0045):
    v = 0.0
    for c in centers:
        u = abs(z - c) / hw
        if u < 1:
            v += math.cos(u * math.pi / 2) ** 2
    return v


def make_shell(name, t, h, d, bands, coll, seed=0):
    g = spine_geom(t)
    R, a, sag = g['R'], g['half_angle'], g['sag']
    # profile columns: (x, y, nx, ny, kind, u)
    cols = []
    for y in (d, sag + 0.03, sag + 0.006):
        cols.append((t / 2, y, 1, 0, 'cover', -3.0))
    N = 30
    for i in range(N + 1):
        phi = a - 2 * a * i / N
        cols.append((R * math.sin(phi), R - R * math.cos(phi), math.sin(phi), -math.cos(phi), 'spine', 1 - i / N))
    for y in (sag + 0.006, sag + 0.03, d):
        cols.append((-t / 2, y, -1, 0, 'cover', -3.0))
    bz = [b * h for b in bands]
    rows = []
    z = 0.0
    while z < h - 1e-6:
        rows.append(z); z += ROW
    rows.append(h)
    bm = bmesh.new()
    uvA = bm.loops.layers.uv.new('UVMap')
    uvF = bm.loops.layers.uv.new('FoilUV')
    grid = []
    vu = {}
    for z in rows:
        line = []
        for (x, y, nx, ny, kind, u) in cols:
            off = 0.0
            if kind == 'spine':
                phi_norm = abs(u - 0.5) * 2          # 0 centre .. 1 edges
                off = 0.0030 * bump(z, bz, 0.0052) * (1 - 0.30 * phi_norm ** 2)
                for e in (z, h - z):
                    if e < 0.007:
                        off += 0.0013 * (1 - e / 0.007) ** 2
                off -= 0.0011 * math.exp(-((1 - phi_norm) / 0.07) ** 2)   # hinge groove
            v = bm.verts.new((x + nx * off, y + ny * off, z))
            vu[v] = u
            line.append(v)
        grid.append(line)
    for i in range(len(rows) - 1):
        for j in range(len(cols) - 1):
            f = bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
            for lp in f.loops:
                lp[uvF].uv = (vu[lp.vert], lp.vert.co.z / h)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # ensure normals point outward (toward -y at the spine)
    ob = mesh_obj(name, bm, coll, smooth=True)
    # flip if the spine normal points inward
    mid_poly = min(ob.data.polygons, key=lambda p: abs(p.center.z - h * 0.5) + abs(p.center.x) * 5 + (p.center.y > 0.04) * 10)
    if mid_poly.normal.y > 0:
        ob.data.flip_normals()
    sol = ob.modifiers.new('Solidify', 'SOLIDIFY')
    sol.thickness = COVER_T; sol.offset = -1; sol.use_even_offset = True
    add_bevel(ob, 0.0008, 2, 50)
    return ob


def make_pages(name, t, h, d, coll, seed=0):
    r = random.Random(seed)
    g = spine_geom(t)
    R = g['R']
    inset_x = t / 2 - COVER_T - 0.0004
    Rin = R - COVER_T - 0.0010
    phi_e = math.asin(inset_x / Rin)
    pts = []
    for i in range(12):                                   # concave spine side (front)
        phi = phi_e - 2 * phi_e * i / 11
        pts.append((Rin * math.sin(phi), R - Rin * math.cos(phi), 'spine'))
    nfore = 26
    yfore = d - SQUARE
    wid = 2 * inset_x
    pts_f = []
    for k in range(nfore):
        x = -inset_x + wid * k / (nfore - 1)
        bulge = 0.0012 * (1 - (2 * x / wid) ** 2)
        pts_f.append((x, yfore + bulge + r.uniform(-0.0005, 0.0005), 'fore'))
    pts_f = pts_f[::-1]  # go from -x to +x ... we need a closed loop: spine (+x -> -x) then fore (-x -> +x)
    pts_f = sorted(pts_f, key=lambda p: p[0])
    loop = pts + pts_f
    n = len(loop)
    # per-column random lift of the top/bottom rims (unevenly cut sheets)
    dz = [r.uniform(-0.0007, 0.0007) for _ in range(n)]
    for _ in range(2):                                    # smooth
        dz = [(dz[i - 1] + 2 * dz[i] + dz[(i + 1) % n]) / 4 for i in range(n)]
    z0, z1 = SQUARE, h - SQUARE
    zs = [z0, z0 + 0.004, (z0 + z1) / 2, z1 - 0.004, z1]
    bm = bmesh.new()
    rowsv = []
    for zi, z in enumerate(zs):
        line = []
        for (x, y, k), e in zip(loop, dz):
            zz = z + e * [1.0, 0.5, 0.0, 0.5, 1.0][zi] * (1 if zi < 2 else -1)
            line.append(bm.verts.new((x, y, zz)))
        rowsv.append(line)
    for i in range(len(zs) - 1):
        for j in range(n):
            bm.faces.new((rowsv[i][j], rowsv[i][(j + 1) % n], rowsv[i + 1][(j + 1) % n], rowsv[i + 1][j]))
    bm.faces.new(rowsv[0][::-1]); bm.faces.new(rowsv[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_obj(name, bm, coll, smooth=True)
    return ob


def pages_mat(name, seed=0):
    mb = MB(name)
    tc = mb.node('ShaderNodeTexCoord', -1400, 0)
    mp = mb.node('ShaderNodeMapping', -1200, 0)
    mp.inputs['Scale'].default_value = (1500, 1.0, 1.0)
    mp.inputs['Location'].default_value = (seed * 0.37, 0, 0)
    mb.link(tc, 'Object', mp, 'Vector')
    wv = mb.node('ShaderNodeTexWave', -900, 0, wave_type='BANDS', bands_direction='X', wave_profile='SAW')
    wv.inputs['Scale'].default_value = 1.0; wv.inputs['Distortion'].default_value = 3.0
    wv.inputs['Detail'].default_value = 2.0; wv.inputs['Detail Scale'].default_value = 1.5
    mb.link(mp, 'Vector', wv, 'Vector')
    nz = mb.node('ShaderNodeTexNoise', -900, -250)
    nz.inputs['Scale'].default_value = 40; nz.inputs['Detail'].default_value = 6
    mb.link(tc, 'Object', nz, 'Vector')
    sep = mb.node('ShaderNodeSeparateXYZ', -900, -500)
    mb.link(tc, 'Object', sep, 'Vector')
    # dusty top / bottom edge: darker toward z extremes
    edge_dust = mb.mapr((sep, 'Z'), 0.0, 0.27, 0, 1, clamp=True, x=-700, y=-500)
    stripe = mb.mapr((wv, 'Fac'), 0, 1, 0.78, 1.0, x=-650, y=0)
    blotch = mb.mapr((nz, 'Fac'), 0.3, 0.7, 0.8, 1.15, x=-650, y=-250)
    cream = (0.70, 0.56, 0.34, 1)
    dirty = (0.16, 0.10, 0.05, 1)
    c = mb.mix('MULTIPLY', cream, stripe, 1.0, x=-400, y=0)
    c = mb.mix('MULTIPLY', c, blotch, 1.0, x=-200, y=0)
    c = mb.mix('MIX', c, dirty, mb.math('MULTIPLY', (nz, 'Fac'), 0.45, x=-400, y=-300), x=0, y=0)
    p = mb.node('ShaderNodeBsdfPrincipled', 300, 0)
    mb.link(c[0], 2, p, 'Base Color')
    p.inputs['Roughness'].default_value = 0.85
    p.inputs['Subsurface Weight'].default_value = 0.12
    p.inputs['Subsurface Scale'].default_value = 0.002
    p.inputs['Subsurface Radius'].default_value = (1.0, 0.7, 0.4)
    bp = mb.node('ShaderNodeBump', 100, -300); bp.inputs['Strength'].default_value = 0.35
    bp.inputs['Distance'].default_value = 0.0004
    mb.link(wv, 'Fac', bp, 'Height'); mb.link(bp, 'Normal', p, 'Normal')
    return mb.finish(p)


def leather_mat(name, base_srgb, wear_srgb, seed=0, foil=None, gold_on=True, wear=1.0, grain=3.0, sheen=0.12, h=0.27):
    mb = MB(name)
    base = srgb(*base_srgb); wearc = srgb(*wear_srgb)
    tc = mb.node('ShaderNodeTexCoord', -2200, 0)
    mp = mb.node('ShaderNodeMapping', -1950, 0)
    mp.inputs['Scale'].default_value = (grain, grain, grain)
    mp.inputs['Location'].default_value = (seed * 0.173, seed * 0.311, seed * 0.097)
    mb.link(tc, 'Object', mp, 'Vector')

    def T(kind, cs):
        t = mb.node('ShaderNodeTexImage', -1650, 0, extension='REPEAT')
        im = bpy.data.images.load(tex_path('fabric_leather_02', kind), check_existing=True)
        im.colorspace_settings.name = cs
        t.image = im; t.projection = 'BOX'; t.projection_blend = 0.3
        mb.link(mp, 'Vector', t, 'Vector')
        return t
    td, tr, tn = T('diff', 'sRGB'), T('rough', 'Non-Color'), T('nor_gl', 'Non-Color')
    nm = mb.node('ShaderNodeNormalMap', -1350, -300); nm.inputs['Strength'].default_value = 0.45
    mb.link(tn, 'Color', nm, 'Color')
    bw = mb.node('ShaderNodeRGBToBW', -1350, 0); mb.link(td, 'Color', bw, 'Color')
    grain_v = mb.mapr((bw, 'Val'), 0.25, 0.75, 0.82, 1.18, x=-1150, y=0)
    # large-scale tonal variation
    nz = mb.node('ShaderNodeTexNoise', -1650, -450)
    nz.inputs['Scale'].default_value = 11; nz.inputs['Detail'].default_value = 8; nz.inputs['Roughness'].default_value = 0.65
    mb.link(tc, 'Object', nz, 'Vector')
    blotch = mb.mapr((nz, 'Fac'), 0.30, 0.70, 0.78, 1.18, x=-1350, y=-450)
    # wear: bevel-normal edge mask + scuffed patches
    bv = mb.node('ShaderNodeBevel', -1650, -750); bv.inputs['Radius'].default_value = 0.0075; bv.samples = 12
    geo = mb.node('ShaderNodeNewGeometry', -1650, -900)
    dot = mb.node('ShaderNodeVectorMath', -1450, -800, operation='DOT_PRODUCT')
    mb.link(bv, 'Normal', dot, 0); mb.link(geo, 'Normal', dot, 1)
    edge = mb.mapr((dot, 'Value'), 0.9995, 0.90, 0, 1, x=-1250, y=-800)
    nz2 = mb.node('ShaderNodeTexNoise', -1650, -1100)
    nz2.inputs['Scale'].default_value = 85; nz2.inputs['Detail'].default_value = 12
    mb.link(tc, 'Object', nz2, 'Vector')
    patch = mb.mapr((nz2, 'Fac'), 0.52, 0.72, 0, 1, x=-1250, y=-1100)
    ao = mb.node('ShaderNodeAmbientOcclusion', -1650, -1300); ao.inputs['Distance'].default_value = 0.02; ao.samples = 6
    # wear amount: edges strongly, patches mostly near edges/ends and spine
    w_edge = mb.math('MULTIPLY', edge, 2.6 * wear, x=-1050, y=-800, clamp=True)
    w_patch = mb.math('MULTIPLY', patch, 0.22 * wear, x=-1050, y=-1100)
    # head/tail of the spine are rubbed hardest (object-space z)
    zs = mb.node('ShaderNodeSeparateXYZ', -1650, -1450); mb.link(tc, 'Object', zs, 'Vector')
    e_lo = mb.mapr((zs, 'Z'), 0.0, 0.045, 1.0, 0.0, x=-1450, y=-1450)
    e_hi = mb.mapr((zs, 'Z'), h - 0.045, h, 0.0, 1.0, x=-1450, y=-1550)
    ends = mb.math('MAXIMUM', e_lo, e_hi, x=-1250, y=-1500)
    nzl = mb.node('ShaderNodeTexNoise', -1650, -1650); nzl.inputs['Scale'].default_value = 16; nzl.inputs['Detail'].default_value = 8
    mb.link(tc, 'Object', nzl, 'Vector')
    scuff = mb.mapr((nzl, 'Fac'), 0.55, 0.75, 0.0, 1.0, x=-1250, y=-1650)
    w_ends = mb.math('MULTIPLY', ends, mb.math('MULTIPLY', scuff, 1.6 * wear, x=-1050, y=-1650), x=-850, y=-1500)
    w_sc = mb.math('MULTIPLY', scuff, 0.09 * wear, x=-1050, y=-1750)
    wmask = mb.math('ADD', mb.math('ADD', w_edge, w_patch, x=-850, y=-900), mb.math('ADD', w_ends, w_sc, x=-700, y=-1550), x=-600, y=-1000, clamp=True)

    col = mb.mix('MULTIPLY', base, grain_v, 1.0, x=-900, y=100)
    col = mb.mix('MULTIPLY', col, blotch, 1.0, x=-700, y=100)
    col = mb.mix('MIX', col, wearc, wmask, x=-500, y=100)
    aoc = mb.mapr((ao, 'AO'), 0.0, 1.0, 0.35, 1.0, x=-700, y=-1300)
    col = mb.mix('MULTIPLY', col, (1, 1, 1, 1), 1.0, x=-300, y=100)
    mb.l.new(aoc[0].outputs[0], col[0].inputs[7])

    p = mb.node('ShaderNodeBsdfPrincipled', 200, 100)
    mb.link(col[0], 2, p, 'Base Color')
    rr = mb.mapr((tr, 'Color'), 0, 1, 0.52, 0.84, x=-1150, y=-200)
    rough = mb.math('ADD', rr, mb.math('MULTIPLY', wmask, 0.25, x=-800, y=-250), x=-600, y=-200, clamp=True)
    mb.link(rough[0], 0, p, 'Roughness')
    p.inputs['Specular IOR Level'].default_value = 0.45
    p.inputs['Coat Weight'].default_value = 0.06; p.inputs['Coat Roughness'].default_value = 0.45
    p.inputs['Sheen Weight'].default_value = sheen; p.inputs['Sheen Roughness'].default_value = 0.5
    p.inputs['Sheen Tint'].default_value = (*[min(1, c * 2 + 0.05) for c in base[:3]], 1)

    nrm = (nm, 'Normal')
    shader = p
    if foil:
        uv = mb.node('ShaderNodeUVMap', -1650, -1600, uv_map='FoilUV')
        ft = mb.node('ShaderNodeTexImage', -1400, -1600, extension='CLIP', interpolation='Cubic')
        im = bpy.data.images.load(foil, check_existing=True); im.colorspace_settings.name = 'Non-Color'
        ft.image = im
        mb.link(uv, 'UV', ft, 'Vector')
        # chipped foil: high-frequency noise knocks out little flecks, more near edges
        nz3 = mb.node('ShaderNodeTexNoise', -1400, -1900)
        nz3.inputs['Scale'].default_value = 700; nz3.inputs['Detail'].default_value = 4
        mb.link(tc, 'Object', nz3, 'Vector')
        chip = mb.mapr((nz3, 'Fac'), 0.54, 0.72, 1.0, 0.0, x=-1150, y=-1900)
        chipw = mb.math('MULTIPLY', chip, mb.math('SUBTRACT', 1.0, mb.math('MULTIPLY', wmask, 1.1, x=-950, y=-1950), x=-800, y=-1950), x=-650, y=-1900)
        sepc = mb.node('ShaderNodeSeparateColor', -1150, -1600); mb.link(ft, 'Color', sepc, 'Color')
        fm = mb.math('MULTIPLY', (sepc, 'Red'), chipw, x=-450, y=-1700, clamp=True)
        lab = (sepc, 'Green')
        col2 = mb.mix('MULTIPLY', col, (0.30, 0.31, 0.36, 1), mb.math('MULTIPLY', lab, 0.92, x=-300, y=-1500), x=-100, y=-150)
        mb.link(col2[0], 2, p, 'Base Color')
        rl = mb.math('SUBTRACT', rough, mb.math('MULTIPLY', lab, 0.18, x=-500, y=-1400), x=-300, y=-300, clamp=True)
        mb.link(rl[0], 0, p, 'Roughness')
        # foil is stamped in: bump the surface down where foil lies
        bp = mb.node('ShaderNodeBump', -100, -400); bp.inputs['Strength'].default_value = 0.8
        bp.inputs['Distance'].default_value = 0.0004; bp.invert = True
        hsum = mb.math('ADD', fm, mb.math('MULTIPLY', lab, 0.45, x=-300, y=-1450), x=-250, y=-1700)
        mb.link(hsum[0], 0, bp, 'Height'); mb.link(nm, 'Normal', bp, 'Normal')
        mb.link(bp, 'Normal', p, 'Normal')
        if gold_on:
            g = mb.node('ShaderNodeBsdfPrincipled', 200, -300)
            gc = mb.mix('MULTIPLY', (0.86, 0.55, 0.17, 1), (mb.mapr((nz3, 'Fac'), 0.3, 0.7, 0.75, 1.1, x=-450, y=-2100)), 1.0, x=-250, y=-2000)
            mb.link(gc[0], 2, g, 'Base Color')
            g.inputs['Metallic'].default_value = 1.0
            gr = mb.mapr((nz3, 'Fac'), 0, 1, 0.22, 0.42, x=-450, y=-2200)
            mb.link(gr[0], 0, g, 'Roughness')
            mb.link(bp, 'Normal', g, 'Normal')
            mix = mb.node('ShaderNodeMixShader', 800, 0)
            mb.link(fm[0], 0, mix, 'Fac')
            mb.link(p, 0, mix, 1); mb.link(g, 0, mix, 2)
            shader = mix
        else:
            # blind tooling: just the bump
            mb.link(bp, 'Normal', p, 'Normal')
    else:
        mb.link(nm, 'Normal', p, 'Normal')
    return mb.finish(shader)


FOIL_DIR = os.path.join(BLEND_DIR, 'foil')


def ensure_foil():
    if not all(os.path.exists(os.path.join(FOIL_DIR, n + '.png')) for n in BOOKS):
        import subprocess
        subprocess.run(['python', '-I', os.path.join(BLEND_DIR, 'make_foil.py')], check=True)


def make_book(name, t, h, d, bands, coll, base, wear_col, seed, foil=None, gold=True, wear=1.0):
    shell = make_shell(name, t, h, d, bands, coll, seed)
    shell.data.materials.append(leather_mat(name + '_leather', base, wear_col, seed, foil, gold, wear, h=h))
    smart_uv(shell)           # UVMap (non-overlapping, for baking); FoilUV stays as authored
    pages = make_pages(name + '_pages', t, h, d, coll, seed)
    pages.data.materials.append(pages_mat(name + '_pages', seed))
    smart_uv(pages)
    pages.parent = shell
    return shell, pages


# Hero layout in world metres (derived from the camera model that reproduces the master reference).
BLUE_X0 = 0.030          # blue spine left edge (x)
GREEN_X0 = 0.121
BLUE_Y, GREEN_Y = 0.012, 0.012
RED_PIVOT = (-0.088, 0.045)   # bottom-right corner of the red book (x, spine-plane y)
RED_LEAN = math.radians(24)


def build_books(coll, far=True):
    ensure_foil()
    out = {}
    specs = {
        'Book1_Code':   dict(base=(38, 58, 112), wear=(92, 104, 142), seed=1, gold=True, wear_amt=1.5),
        'Book2_Moving': dict(base=(42, 66, 54), wear=(96, 114, 94), seed=2, gold=True, wear_amt=1.5),
        'Book3_Untold': dict(base=(86, 40, 48), wear=(150, 112, 108), seed=3, gold=True, wear_amt=1.9),
    }
    for nm, sp in BOOKS.items():
        s = specs[nm]
        foil = os.path.join(FOIL_DIR, nm + '.png')
        sh, pg = make_book(nm, sp['t'], sp['h'], sp['d'], sp['bands'], coll, s['base'], s['wear'], s['seed'],
                           foil, s['gold'], s['wear_amt'])
        out[nm] = sh
    b1, b2, b3 = out['Book1_Code'], out['Book2_Moving'], out['Book3_Untold']
    t1, t2, t3 = BOOKS['Book1_Code']['t'], BOOKS['Book2_Moving']['t'], BOOKS['Book3_Untold']['t']
    b1.location = (BLUE_X0 + t1 / 2, BLUE_Y, 0.0012)    # 1.2 mm up: the evaluated bevel sinks 1.1 mm otherwise
    b2.location = (GREEN_X0 + t2 / 2, GREEN_Y, 0.0012)
    place_red(b3)
    if far:
        out.update(build_background(coll))
    return out


RED_Y = float(__import__("os").environ.get("RED_Y", "0.035"))   # was 0.084 (fitted); forward so a hand can reach it from the front-right without passing through blue


def place_red(b3):
    """Red book as fitted to the master (rotation from the image: leans right, yawed -17 deg). Position: touches the
    shelf and blue's left face at 1 mm (the rigid body margins add up to 1 mm), so it starts at rest."""
    b3.rotation_euler = (0.0, math.radians(20.5), 0.0)   # yaw 0 (was -16.7): the top edge then lies along blue's cover, inside its span
    R = b3.rotation_euler.to_matrix()
    pts = [R @ v.co for v in b3.data.vertices]
    max_x = max(p.x for p in pts); min_z = min(p.z for p in pts)
    b3.location = Vector((BLUE_X0 - 0.0010 - max_x, RED_Y, 0.0010 - min_z))   # 1 mm = 2 x the 0.5 mm rigid body margin


def build_background(coll):
    r = random.Random(7)
    PALE = ((104, 98, 84), (156, 150, 134))
    out = {}
    # right of the trio, as in the master: a big pale old tome, tall old books with spine text, a red book far right
    specs = [  # name, x0, t, h, y, colours, seed
        ('Far_0', 0.184, 0.090, 0.262, 0.075, ((64, 72, 58), (120, 126, 104)), 11),
        ('Far_1', 0.272, 0.052, 0.305, 0.055, PALE, 12),
        ('Far_2', 0.326, 0.040, 0.316, 0.050, ((90, 82, 66), (140, 128, 104)), 13),
        ('Far_3', 0.368, 0.042, 0.300, 0.050, PALE, 14),
        ('Far_4', 0.412, 0.046, 0.262, 0.050, ((84, 52, 36), (140, 104, 78)), 15),
        ('Far_5', 0.460, 0.058, 0.300, 0.055, ((104, 38, 40), (158, 108, 100)), 16),
        ('Far_6', 0.522, 0.044, 0.285, 0.050, ((52, 60, 78), (112, 118, 138)), 17),
    ]
    for nm, x0, t, h, y, col, sd in specs:
        bands = sorted(r.sample([0.1, 0.22, 0.34, 0.46, 0.58, 0.72, 0.84], r.choice([4, 5])))
        sh, pg = make_book(nm, t, h, 0.2, bands, coll, col[0], col[1], sd, None, False, 1.3)
        sh.location = (x0 + t / 2, y, 0.0)
        out[nm] = sh
    # second, deeper row behind so the right-hand side feels full
    palette = [((70, 54, 40), (126, 104, 80)), ((58, 62, 70), (112, 116, 124)), ((86, 78, 58), (150, 140, 112)),
               ((40, 54, 46), (96, 112, 100)), ((92, 46, 36), (146, 100, 84))]
    x = 0.20
    for i in range(7):
        t = r.uniform(0.04, 0.075); h = r.uniform(0.29, 0.33)
        bands = sorted(r.sample([0.1, 0.22, 0.34, 0.46, 0.58, 0.72, 0.84], r.choice([4, 5])))
        bs, wr = palette[i % len(palette)]
        nm = 'Back_%d' % i
        sh, pg = make_book(nm, t, h, 0.18, bands, coll, bs, wr, 50 + i, None, False, 1.3)
        sh.location = (x + t / 2, 0.15, 0.0)
        x += t + 0.003
        out[nm] = sh
    return out
