"""V2 reach hand, take 2: Human Base Meshes hand (CC0) re-proportioned (shorter, softer fingers) + navy ribbed-knit sweater sleeve
that runs off the lower-left of the frame, soft peach skin with SSS.  Posed by 2D fitting (hand_track/fit_hand2.py) and keyframed by
v2_reach.py.   Import from Blender:  import v2_hand2 as H;  parts = H.build(coll)

Rest space = bundle space of the base hand (metres at scale 1): wrist at the origin, fingers point -Z, dorsum faces -Y, thumb +X, forearm +Z.
Armature object matrix = world placement (translation of the wrist, rotation, uniform scale); pose bones: 'hand' (wrist) + finger joints.
"""
import sys, os, math, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..')); sys.path.insert(0, HERE)
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
import b_common as BC
from b_common import MB, srgb, mesh_obj
import b_hand

# proportions of the re-shaped hand (tuned against the GIF in hand_track/)
WX, WY, WZ = 0.95, 1.08, 1.20     # palm width / thickness scale (fitted to the GIF, hand_track/fit2.py params sx, sy)
FLEN = 1.10           # finger length vs the base mesh
FWID = 0.95           # finger thickness
Z_MCP = -0.088        # bundle z of the knuckle line: fingers are scaled about it
FSPACE = float(os.environ.get('HM5_FSPACE', 0.80))   # HM5: finger pitch vs the base mesh (fingers closer together = relaxed hand, no rake)
X_MID = 0.0022        # centre of the four finger columns

# knit sleeve (bundle-space metres, forearm +Z, wrist at 0)
SLV = dict(z_cuff0=0.030, z_cuff1=0.075, z_end=0.62, r_cuff=0.0372, r_body0=0.0530, r_body1=0.0529, ribs_cuff=60, ribs_body=64)   # HM5: chunkier ribs (was 84 / 96)


def reshape(ob, flen=FLEN, fwid=FWID):
    """Shorten + thicken the four fingers about their knuckle line (mesh edit, before the rig is generated)."""
    cols = {k: v for k, v in b_hand.FINGERS.items()}
    for v in ob.data.vertices:
        if v.co.z > Z_MCP + 0.004:
            continue
        best = None
        for nm, (xc, xw, *_r) in cols.items():
            if abs(v.co.x - xc) < xw + 0.0055:
                best = (xc, xw)
                break
        t = min(1.0, max(0.0, (Z_MCP + 0.004 - v.co.z) / 0.02))        # blend in below the knuckles
        z = Z_MCP + (v.co.z - Z_MCP) * (1 + (flen - 1) * t)
        x = v.co.x
        if best:
            x = best[0] + (v.co.x - best[0]) * (1 + (fwid - 1) * t)
        if FSPACE != 1.0 and abs(v.co.x) < 0.066:
            tt = min(1.0, max(0.0, (Z_MCP + 0.004 - v.co.z) / 0.008))
            x = X_MID + (x - X_MID) * (1 + (FSPACE - 1) * tt)
        v.co.z, v.co.x = z, x
    # same for the joint table the armature is generated from
    nf = {}
    for nm, (xc, xw, zm, zp, zd, zt) in cols.items():
        f = lambda z: Z_MCP + (z - Z_MCP) * flen if z < Z_MCP + 0.004 else z
        nf[nm] = (X_MID + (xc - X_MID) * FSPACE, xw * fwid, zm, f(zp), f(zd), f(zt))
    b_hand.FINGERS.update(nf)
    # palm width / thickness (the GIF hand is chunkier than the base mesh): scale the mesh, the finger table and the thumb joints together
    if WX != 1.0 or WY != 1.0 or WZ != 1.0:
        for v in ob.data.vertices:
            v.co.x *= WX; v.co.y *= WY; v.co.z *= WZ
        b_hand.FINGERS.update({k: (xc * WX, xw * WX, zm * WZ, zp * WZ, zd * WZ, zt * WZ) for k, (xc, xw, zm, zp, zd, zt) in b_hand.FINGERS.items()})
        b_hand.THUMB[:] = [(x * WX, y * WY, z * WZ) for (x, y, z) in b_hand.THUMB]


DORSAL_Y = (0.40, 0.56)         # generated-Y window of the dorsal mask
KNUCKLE = float(os.environ.get('HM5_KNUCKLE', 1.0))     # HM5: strength of the sculpted knuckle bumps (0 = off)
VEIN = float(os.environ.get('HM5_VEIN', 1.0))           # HM5: vein / tendon / crease map strength (0 = off)


def knuckle_geom(ob, k=KNUCKLE):
    """HM5: lift the dorsal skin over the four MCP knuckles (+ a little over the PIPs).  Mesh edit in rest space, before the rig is generated."""
    if k <= 0:
        return
    amp = {'index': 0.0072, 'middle': 0.0080, 'ring': 0.0064, 'pinky': 0.0045}
    for v in ob.data.vertices:
        if v.co.y > 0.0 or v.co.z < -0.20:
            continue
        dy = 0.0
        for nm, (xc, xw, zm, zp, zd, zt) in b_hand.FINGERS.items():
            gx = math.exp(-((v.co.x - xc) / (xw * 1.4)) ** 2)
            dy += amp[nm] * gx * math.exp(-((v.co.z - (zm + 0.002)) / 0.010) ** 2)
            dy += 0.40 * amp[nm] * gx * math.exp(-((v.co.z - zp) / 0.008) ** 2)
        v.co.y -= k * dy * min(1.0, -v.co.y / 0.008)


def detail_map(ob):
    """HM5: paint the vein / crease map for this mesh and return (image, bbmin, dims) for the skin shader (sampled through Generated coords)."""
    import v2_handmaps as HMAP
    V = np.array([v.co[:] for v in ob.data.vertices])
    bbmin, dims = V.min(0), V.max(0) - V.min(0)
    m = HMAP.make(b_hand.FINGERS)
    img = bpy.data.images.new('HandDetail', HMAP.W, HMAP.H, alpha=False, float_buffer=False)
    img.colorspace_settings.name = 'Non-Color'
    rgba = np.concatenate([m, np.ones(m.shape[:2] + (1,), np.float32)], -1)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img, bbmin, dims


def skin_soft(det=None):
    """Smooth warm peach skin, strong SSS glow, a little redder at knuckles/fingertips, almost no pores (the GIF hand is soft and stylised)."""
    mb = MB('Skin2')
    tc = mb.node('ShaderNodeTexCoord', -1600, 0)
    mp = mb.node('ShaderNodeMapping', -1400, 0)
    mp.inputs['Scale'].default_value = (1, 1, 1)
    mb.link(tc, 'Object', mp, 'Vector')
    red = mb.node('ShaderNodeAttribute', -1400, -300, attribute_name='redness')
    nz = mb.node('ShaderNodeTexNoise', -1200, -100)
    nz.inputs['Scale'].default_value = 60; nz.inputs['Detail'].default_value = 3
    mb.link(mp, 'Vector', nz, 'Vector')
    base = mb.mix('MIX', srgb(220, 144, 122), srgb(228, 158, 136), (nz, 'Fac'), x=-1000, y=0)
    base = mb.mix('MIX', base, srgb(214, 122, 110), mb.math('MULTIPLY', (red, 'Fac'), 0.50, x=-1000, y=-300), x=-800, y=0)
    p = mb.node('ShaderNodeBsdfPrincipled', 0, 0)
    detail = None
    if det is not None and VEIN > 0:
        import v2_handmaps as HMAP
        img, bbmin, dims = det
        gen = mb.node('ShaderNodeTexCoord', -2600, -900)
        mp2 = mb.node('ShaderNodeMapping', -2400, -900)
        mp2.inputs['Scale'].default_value = (dims[0] / (HMAP.X1 - HMAP.X0), 1.0, dims[2] / (HMAP.Z1 - HMAP.Z0))
        mp2.inputs['Location'].default_value = ((bbmin[0] - HMAP.X0) / (HMAP.X1 - HMAP.X0), 0.0, (bbmin[2] - HMAP.Z0) / (HMAP.Z1 - HMAP.Z0))
        mb.link(gen, 'Generated', mp2, 'Vector')
        sp2 = mb.node('ShaderNodeSeparateXYZ', -2200, -900); mb.link(mp2, 'Vector', sp2, 'Vector')
        cb = mb.node('ShaderNodeCombineXYZ', -2000, -900); mb.link(sp2, 'X', cb, 'X'); mb.link(sp2, 'Z', cb, 'Y')
        tx = mb.node('ShaderNodeTexImage', -1800, -900); tx.image = img; tx.interpolation = 'Linear'; tx.extension = 'CLIP'
        mb.link(cb, 'Vector', tx, 'Vector')
        sc = mb.node('ShaderNodeSeparateColor', -1500, -900); mb.link(tx, 'Color', sc, 'Color')
        # dorsal mask from the generated Y (the back of the hand faces -Y): 1 on the back, 0 on the palm side
        ysp = mb.node('ShaderNodeSeparateXYZ', -2200, -1150); mb.link(gen, 'Generated', ysp, 'Vector')
        dm = mb.node('ShaderNodeMapRange', -1900, -1150); dm.interpolation_type = 'SMOOTHSTEP'
        dm.inputs['From Min'].default_value = DORSAL_Y[1]; dm.inputs['From Max'].default_value = DORSAL_Y[0]
        mb.link(ysp, 'Y', dm, 'Value')
        vein = mb.math('MULTIPLY', (sc, 'Red'), (dm, 'Result'), x=-1300, y=-900)
        tend = mb.math('MULTIPLY', (sc, 'Blue'), (dm, 'Result'), x=-1300, y=-1050)
        crease = mb.math('MULTIPLY', (sc, 'Green'), (dm, 'Result'), x=-1300, y=-1200)
        detail = dict(vein=vein, tend=tend, crease=crease)
        # colour: veins a touch cooler / bluer, knuckles + creases a touch redder
        vt = mb.mix('MIX', base, srgb(120, 110, 150), mb.math('MULTIPLY', vein, 0.50 * VEIN, x=-700, y=-600), x=-600, y=-300)
        rt = mb.mix('MIX', vt, srgb(196, 104, 92), mb.math('MULTIPLY', mb.math('ADD', tend, crease, x=-900, y=-700), 0.28 * VEIN, x=-700, y=-700), x=-400, y=-300)
        base = rt
    mb.link(base[0], 2, p, 'Base Color')
    p.inputs['Subsurface Weight'].default_value = 0.55
    p.inputs['Subsurface Radius'].default_value = (1.0, 0.30, 0.18)
    p.inputs['Subsurface Scale'].default_value = 0.012
    p.inputs['Roughness'].default_value = 0.52
    p.inputs['Specular IOR Level'].default_value = 0.45
    p.inputs['Sheen Weight'].default_value = 0.5; p.inputs['Sheen Roughness'].default_value = 0.4
    p.inputs['Sheen Tint'].default_value = srgb(240, 190, 160)
    bp = mb.node('ShaderNodeBump', -300, -400); bp.inputs['Strength'].default_value = 0.08; bp.inputs['Distance'].default_value = 0.0004
    nz2 = mb.node('ShaderNodeTexNoise', -600, -500); nz2.inputs['Scale'].default_value = 500; nz2.inputs['Detail'].default_value = 4
    mb.link(mp, 'Vector', nz2, 'Vector'); mb.link(nz2, 'Fac', bp, 'Height')
    if detail is None:
        mb.link(bp, 'Normal', p, 'Normal')
    else:
        # veins/tendons raise, creases dent: height = vein*1.0 + tendon*0.55 - crease*0.9 (+0.5 so the Bump node sees a positive field)
        h = mb.math('ADD', mb.math('SUBTRACT', mb.math('ADD', detail['vein'], mb.math('MULTIPLY', detail['tend'], 0.55, x=-900, y=-1350), x=-700, y=-1300),
                                   mb.math('MULTIPLY', detail['crease'], 0.9, x=-900, y=-1450), x=-500, y=-1300), 0.5, x=-300, y=-1300)
        bp2 = mb.node('ShaderNodeBump', -150, -600); bp2.inputs['Strength'].default_value = 1.25 * VEIN; bp2.inputs['Distance'].default_value = 0.0007
        mb.link(h[0], 0, bp2, 'Height'); mb.link(bp, 'Normal', bp2, 'Normal'); mb.link(bp2, 'Normal', p, 'Normal')
    return mb.finish(p)


def knit_mat(name='Knit', ribs=96):
    """Navy ribbed knit: u around the arm, v along it.  Rib bump along the arm + fine stitch noise + fuzzy sheen at grazing angles."""
    mb = MB(name)
    tc = mb.node('ShaderNodeTexCoord', -1700, 0)
    sp = mb.node('ShaderNodeSeparateXYZ', -1500, 0); mb.link(tc, 'UV', sp, 'Vector')
    # ribs: sin(u * 2*pi * ribs): bump height along u; stitch V-pattern: small diagonal waves along v
    rib = mb.math('SINE', mb.math('MULTIPLY', (sp, 'X'), 2 * math.pi * ribs, x=-1300, y=100), x=-1150, y=100)
    ribh = mb.math('ADD', mb.math('MULTIPLY', rib, 0.5, x=-1000, y=100), 0.5, x=-850, y=100)
    st = mb.math('SINE', mb.math('ADD', mb.math('MULTIPLY', (sp, 'Y'), 2 * math.pi * 420, x=-1300, y=-100),
                                 mb.math('MULTIPLY', mb.math('ABSOLUTE', rib, x=-1300, y=-200), 2.2, x=-1150, y=-200), x=-1000, y=-100), x=-850, y=-100)
    stitch = mb.math('ADD', mb.math('MULTIPLY', st, 0.25, x=-700, y=-100), 0.5, x=-550, y=-100)
    nz = mb.node('ShaderNodeTexNoise', -1300, -400); nz.inputs['Scale'].default_value = 900; nz.inputs['Detail'].default_value = 2
    mb.link(tc, 'Generated', nz, 'Vector')
    h = mb.math('ADD', mb.math('MULTIPLY', ribh, 0.8, x=-500, y=0), mb.math('ADD', mb.math('MULTIPLY', stitch, 0.35, x=-500, y=-100), mb.math('MULTIPLY', (nz, 'Fac'), 0.25, x=-500, y=-200), x=-350, y=-150), x=-200, y=-50)
    bp = mb.node('ShaderNodeBump', 0, -300); bp.inputs['Strength'].default_value = 1.9; bp.inputs['Distance'].default_value = 0.0022
    mb.link(h[0], 0, bp, 'Height')
    # colour: navy, a touch lighter on the rib crests
    c = mb.mix('MIX', srgb(12, 26, 84), srgb(28, 50, 128), ribh, x=-100, y=200)
    p = mb.node('ShaderNodeBsdfPrincipled', 300, 0)
    mb.link(c[0], 2, p, 'Base Color')
    p.inputs['Roughness'].default_value = 0.88
    p.inputs['Sheen Weight'].default_value = 0.35; p.inputs['Sheen Roughness'].default_value = 0.45
    p.inputs['Sheen Tint'].default_value = srgb(150, 165, 210)
    p.inputs['Specular IOR Level'].default_value = 0.2
    mb.link(bp, 'Normal', p, 'Normal')
    return mb.finish(p)


def sleeve_profile(z, fore):
    """radius of the sleeve at height z (bundle space).  The cuff hugs the forearm; the body bells out and overhangs the cuff a little."""
    s = SLV
    if z <= s['z_cuff1']:
        # HM5: thicker folded cuff = a rolled bead at the hand end of the cuff + a slightly fuller band
        return s['r_cuff'] * 1.02 + 0.0032 * math.exp(-((z - s['z_cuff0'] - 0.004) / 0.0075) ** 2)
    t = (z - s['z_cuff1']) / (s['z_end'] - s['z_cuff1'])
    r = s['r_body0'] + (s['r_body1'] - s['r_body0']) * min(1.0, t * 2.2)
    # overhang bulge right above the cuff, relaxing over 2.5 cm
    k = math.exp(-((z - s['z_cuff1']) / 0.014) ** 2)
    return r * (1 + 0.04 * k)


def build_sleeve(coll, ao, ob_hand, folds=True, seed=3):
    s = SLV
    nu = 192                          # 3 vertices per body rib (smooth sin profile)
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 2 * math.pi, 6)
    # forearm axis offset: follow the centre of the hand mesh's forearm (small)
    zs = [s['z_cuff0']]
    while zs[-1] < s['z_end']:
        z = zs[-1]
        zs.append(z + (0.0015 if z < s['z_cuff1'] + 0.03 else 0.006))
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new('UVMap')
    grid = []
    for z in zs:
        row = []
        in_cuff = z <= s['z_cuff1']
        r0 = sleeve_profile(z, None)
        nrib = s['ribs_cuff'] if in_cuff else s['ribs_body']
        for i in range(nu):
            a = 2 * math.pi * i / nu
            amp = 0.0015 if in_cuff else 0.0011
            r = r0 + amp * math.sin(a * nrib)
            if folds and not in_cuff:
                t = (z - s['z_cuff1'])
                big = 0.0032 * math.sin(3 * a + 7.0 * t + ph[0]) + 0.0022 * math.sin(5 * a - 11.0 * t + ph[1]) + 0.0015 * math.sin(8 * a + 17 * t + ph[2])
                r += big * min(1.0, t / 0.04)
            # slightly flattened (the forearm is an ellipse: wider across than deep)
            row.append(bm.verts.new((r * 1.00 * math.cos(a), r * 0.92 * math.sin(a), z)))
        grid.append(row)
    for k in range(len(zs) - 1):
        for i in range(nu):
            f = bm.faces.new((grid[k][i], grid[k][(i + 1) % nu], grid[k + 1][(i + 1) % nu], grid[k + 1][i]))
            us = (i / nu, (i + 1) / nu if i + 1 < nu else 1.0, (i + 1) / nu if i + 1 < nu else 1.0, i / nu)
            vs = (zs[k] * 4, zs[k] * 4, zs[k + 1] * 4, zs[k + 1] * 4)
            for lp, u, v in zip(f.loops, us, vs):
                lp[uvl].uv = (u, v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = mesh_obj('Sleeve', bm, coll, smooth=True)
    sol = ob.modifiers.new('Solidify', 'SOLIDIFY'); sol.thickness = 0.004; sol.offset = -1
    ob.data.materials.append(knit_mat('Knit', s['ribs_body']))
    vg = ob.vertex_groups.new(name='forearm')
    vg.add(list(range(len(ob.data.vertices))), 1.0, 'REPLACE')
    md = ob.modifiers.new('Armature', 'ARMATURE'); md.object = ao
    ob.parent = ao
    return ob


def build(coll, flen=FLEN, fwid=FWID, sleeve=True):
    """Hand mesh + rig + soft skin + nails + sleeve.  Returns dict(mesh, rig, nails, sleeve)."""
    ob = b_hand.load_hand_mesh(coll)
    reshape(ob, flen, fwid)
    knuckle_geom(ob)
    det = detail_map(ob) if VEIN > 0 else None
    ao = b_hand.build_armature(ob, coll)
    b_hand.set_redness(ob)
    ob.data.materials.clear()
    ob.data.materials.append(skin_soft(det))
    b_hand.weights_auto(ob, ao)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_move_to_index(modifier='Subsurf', index=0)
    nails = []
    nail_size = {'index': (0.0046, 0.0066, 0.0010), 'middle': (0.0048, 0.0068, 0.0010),
                 'ring': (0.0044, 0.0062, 0.0010), 'pinky': (0.0037, 0.0050, 0.0009)}
    for nm, sz in nail_size.items():
        nails.append(b_hand.make_nail('Nail_' + nm, ao, nm + '.03', 0.50, sz, ob))
    nails.append(b_hand.make_nail('Nail_thumb', ao, 'thumb.03', 0.50, (0.0058, 0.0080, 0.0011), ob))
    for n in nails:
        n.data.materials.clear(); n.data.materials.append(bpy.data.materials.get('Nail') or b_hand.nail_mat())
    out = dict(mesh=ob, rig=ao, nails=nails)
    if sleeve:
        out['sleeve'] = build_sleeve(coll, ao, ob)
    ob.parent = ao
    return out


# ------------------------------------------------------------------------------------------------ pose
BONES = ['hand', 'index.01', 'index.02', 'index.03', 'middle.01', 'middle.02', 'middle.03', 'ring.01', 'ring.02', 'ring.03',
         'pinky.01', 'pinky.02', 'pinky.03', 'thumb.01', 'thumb.02', 'thumb.03']


def world_matrix(t, rotvec, scale):
    """Armature object matrix: translation of the wrist, rotation given as a rotation vector (axis * angle, radians), uniform scale."""
    rv = Vector(rotvec)
    ang = rv.length
    R = Matrix.Rotation(ang, 4, rv.normalized()) if ang > 1e-9 else Matrix.Identity(4)
    return Matrix.Translation(Vector(t)) @ R @ Matrix.Scale(scale, 4)


def apply_pose(ao, P):
    """P: dict with t(3), rv(3), s, and bone -> (x, y, z) degrees (Euler XYZ, local)."""
    ao.matrix_world = world_matrix(P['t'], P['rv'], P['s'])
    for nm in BONES:
        pb = ao.pose.bones[nm]
        pb.rotation_mode = 'XYZ'
        x, y, z = P['bones'].get(nm, (0, 0, 0))
        pb.rotation_euler = Euler((math.radians(x), math.radians(y), math.radians(z)), 'XYZ')


def export_model(path, ob, ao):
    """Rest mesh + skinning weights + rest bone matrices -> npz (numpy FK in fit_hand2.py)."""
    me = ob.data
    V = np.array([v.co[:] for v in me.vertices], float)
    tris = []
    for p in me.polygons:
        vs = list(p.vertices)
        for k in range(1, len(vs) - 1):
            tris.append((vs[0], vs[k], vs[k + 1]))
    bones = list(ao.data.bones)
    names = [b.name for b in bones]
    idx = {n: i for i, n in enumerate(names)}
    W = np.zeros((len(V), len(bones)))
    for v in me.vertices:
        for g in v.groups:
            nm = ob.vertex_groups[g.group].name
            if nm in idx:
                W[v.index, idx[nm]] = g.weight
    rest = np.array([np.array(b.matrix_local) for b in bones])
    parent = np.array([idx[b.parent.name] if b.parent else -1 for b in bones])
    heads = np.array([b.head_local[:] for b in bones]); tails = np.array([b.tail_local[:] for b in bones])
    extra = {}
    for nm in ('Sleeve',):
        so = bpy.data.objects.get(nm)
        if so is not None:
            extra['SV'] = np.array([v.co[:] for v in so.data.vertices], float)
            st = []
            for p in so.data.polygons:
                vs = list(p.vertices)
                for k in range(1, len(vs) - 1):
                    st.append((vs[0], vs[k], vs[k + 1]))
            extra['ST'] = np.array(st)
    np.savez(path, V=V, T=np.array(tris), W=W, rest=rest, parent=parent, names=np.array(names), heads=heads, tails=tails, **extra)
    print('EXPORT', path, V.shape, len(tris), 'tris', len(bones), 'bones')
