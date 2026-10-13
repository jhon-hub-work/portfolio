"""Shared helpers for the web export (library\\blender\\export). Blender 5.2 headless."""
import bpy, bmesh, math, os, sys, json
from mathutils import Vector, Matrix, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))     # blender\ (b_spec ...)
WORK = os.path.join(HERE, 'work')
TEX = os.path.join(WORK, 'tex')
OUT = r'D:\Work\Claude\portfolio\assets\library'
os.makedirs(TEX, exist_ok=True)

HERO_LOC = Vector((-0.75, -1.0, 0.322))
HERO_YAW = -34.0
BOOKS = ['Book1_Code', 'Book2_Moving', 'Book3_Untold']
HAND_PARTS = ['Hand', 'Nail_index', 'Nail_middle', 'Nail_ring', 'Nail_pinky', 'Nail_thumb',
              'Cuff_Band', 'Cuff_Flap', 'Cuff_Button', 'Cuff_ButtonHoles', 'Cuff_Sleeve']
FIRE_PREFIX = ('Fire_Domain', 'Fire_Flow', 'Fire_Spot', 'Spark_')


def set_hero_cam(sc, wide=True):
    """The hero camera exactly as build_scene.py sets it for the 16:9 final renders."""
    cam = sc.camera
    cam.animation_data_clear()
    cam.location = HERO_LOC
    cam.rotation_euler = (math.radians(90), 0, math.radians(HERO_YAW))
    cd = cam.data
    cd.sensor_width = 36
    if wide:
        cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 24.0
        cd.lens = 1895.0 / 715.0 * 24.0
        cd.shift_y = -244.5 / 715.0
    else:
        cd.lens = 58.66; cd.shift_y = -0.2102
    return cam


def drop_fire_sim(keep_lights=True):
    for ob in list(bpy.data.objects):
        if ob.name.startswith(FIRE_PREFIX):
            bpy.data.objects.remove(ob, do_unlink=True)


def evaluated_copy(ob, name, disable_armature=True, apply_world=False, coll=None):
    """New mesh object = the evaluated mesh of ob (modifiers applied, UVs/groups kept)."""
    for m in ob.modifiers:
        if m.type == 'ARMATURE' and disable_armature:
            m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
    me.name = name
    new = bpy.data.objects.new(name, me)
    for vg in ob.vertex_groups:
        new.vertex_groups.new(name=vg.name)
    for slot in ob.material_slots:
        pass
    (coll or ob.users_collection[0]).objects.link(new)
    new.parent = ob.parent
    new.parent_type = ob.parent_type
    new.parent_bone = ob.parent_bone
    new.matrix_parent_inverse = ob.matrix_parent_inverse.copy()
    new.matrix_basis = ob.matrix_basis.copy()
    bpy.context.view_layer.update()
    return new


def decimate(ob, ratio=None, target_tris=None, delimit=None):
    me = ob.data
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    if ratio is None:
        ratio = min(1.0, target_tris / max(n, 1))
    # triangulate first: collapse works on tris anyway
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    md = ob.modifiers.new('Decimate', 'DECIMATE')
    md.decimate_type = 'COLLAPSE'; md.ratio = ratio; md.use_collapse_triangulate = True
    if delimit:
        md.delimit = delimit
    sel(ob)
    bpy.ops.object.modifier_apply(modifier=md.name)
    me.calc_loop_triangles()
    return n, len(me.loop_triangles)


def sel(ob):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob


def sel_many(obs, active=None):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or obs[0]


def frustum_planes(sc, cam, xs=1.55, ys=1.25):
    """World-space (point, normal-inward) side planes of the hero view, widened for ultra-wide windows + parallax."""
    fr = cam.data.view_frame(scene=sc)               # 4 corners at z = -1.. in camera space (shift included)
    cx = sum(v.x for v in fr) / 4; cy = sum(v.y for v in fr) / 4
    cs = [Vector(((v.x - cx) * xs + cx, (v.y - cy) * ys + cy, v.z)) for v in fr]
    M = cam.matrix_world
    o = M.translation
    w = [M @ v for v in cs]
    planes = []
    for i in range(4):
        a, b = w[i], w[(i + 1) % 4]
        n = (a - o).cross(b - o).normalized()
        planes.append((o.copy(), n))
    ctr = M @ Vector((cx, cy, fr[0].z))
    out = []
    for p, n in planes:
        if (ctr - p).dot(n) < 0:
            n = -n
        out.append((p, n))
    return out


def crop_to_frustum(ob, planes):
    """Cut the object's mesh to the (widened) view frustum: bisect + drop what is outside."""
    mw = ob.matrix_world; mi = mw.inverted()
    bm = bmesh.new(); bm.from_mesh(ob.data)
    for p, n in planes:
        pl = mi @ p
        nl = (mw.to_3x3().transposed() @ n).normalized()      # plane normal into local space = mw^T n
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        res = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=pl, plane_no=nl, clear_inner=True, clear_outer=False)
        # clear_inner removes the side opposite the normal -> keep the inside (normal points inward)
        bm.verts.ensure_lookup_table()
    bm.to_mesh(ob.data); bm.free()


def cull_backfaces(ob, cam_loc, thr=0.2):
    """Drop faces that face away from the camera by more than thr (cos)."""
    mw = ob.matrix_world; mi = mw.inverted()
    cl = mi @ cam_loc
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bad = []
    for f in bm.faces:
        n = f.normal
        d = (f.calc_center_median() - cl).normalized()
        if n.dot(d) > thr:
            bad.append(f)
    bmesh.ops.delete(bm, geom=bad, context='FACES')
    bm.to_mesh(ob.data); bm.free()
    return len(bad)


def ensure_bake_image(mat, img, size_name='BakeTarget'):
    """Add an image node to the material and make it the active (bake target) node."""
    nt = mat.node_tree
    nd = nt.nodes.new('ShaderNodeTexImage')
    nd.image = img; nd.name = nd.label = size_name
    nt.nodes.active = nd
    for n in nt.nodes:
        n.select = False
    nd.select = True
    return nd


def new_image(name, w, h, color=(0, 0, 0, 1), float_buf=False, noncolor=False):
    img = bpy.data.images.new(name, w, h, alpha=False, float_buffer=float_buf)
    img.generated_color = color
    if noncolor:
        img.colorspace_settings.name = 'Non-Color'
    return img


def save_image(img, path, scene=None, standard=False):
    """Save with the scene's view transform (display-referred, like the poster) or Standard (exact sRGB for colour data)."""
    sc = scene or bpy.context.scene
    vs = sc.view_settings
    if standard:
        old = (vs.view_transform, vs.look, vs.exposure)
        vs.view_transform = 'Standard'; vs.look = 'None'; vs.exposure = 0.0
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGB'
    sc.render.image_settings.color_depth = '8'
    img.save_render(path, scene=sc)
    if standard:
        vs.view_transform, vs.look, vs.exposure = old
    return path


def layout_book_uv(ob, R, rect, spine_px_per_m=None):
    """Hand-laid UVs for a book mesh (shell, optionally with its page block joined in) inside the pixel rect (ox, oy, w, h) of an
    R x R atlas.  Book frame: x thickness, y depth (spine arc at y ~ 0), z height.  The spine (gold title) gets the highest density,
    the two cover boards ~60 % of it, head / tail / fore-edge (page block) rims the rest.  Faces are classified by position + normal."""
    from b_spec import spine_geom
    ox, oy, tw, th = rect
    me = ob.data
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    t, d, h = x1 - x0, y1 - y0, z1 - z0
    sag = spine_geom(t)['sag']
    y_sp = sag + 0.002
    m = 5.0                                         # px margin around every panel
    ds = (th - 2 * m) / h                           # spine: full tile height (px per metre)
    ds = min(ds, 0.45 * tw / t)
    if spine_px_per_m:
        ds = min(ds, spine_px_per_m)
    w_s = t * ds
    dc = min((tw - w_s - 5 * m) / (2 * max(y1 - y_sp, 1e-3)), (th - 2 * m) * 0.62 / h)
    rim = 0.35 * dc
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    bm = bmesh.new(); bm.from_mesh(me)
    uv = bm.loops.layers.uv.new('UVMap')
    cw = (y1 - y_sp) * dc
    cu0 = m + w_s + m
    base_v = m + h * dc + m
    for f in bm.faces:
        n = f.normal; c = f.calc_center_median()
        if c.y < y_sp and n.y < 0.2:
            kind = 'spine'
        elif n.x > 0.5:
            kind = 'cf'
        elif n.x < -0.5:
            kind = 'cb'
        elif n.y > 0.5:
            kind = 'fore'
        else:
            kind = 'rim'
        for lp_ in f.loops:
            p = lp_.vert.co
            if kind == 'spine':
                u, v = m + (p.x - x0) * ds, m + (p.z - z0) * ds
            elif kind == 'cf':
                u, v = cu0 + (p.y - y_sp) * dc, m + (p.z - z0) * dc
            elif kind == 'cb':
                u, v = cu0 + cw + m + (y1 - p.y) * dc, m + (p.z - z0) * dc
            elif kind == 'fore':
                u, v = cu0 + 2 * (t * rim + m) + (p.x - x0) * rim, base_v + (p.z - z0) * rim * 0.6
            else:
                u, v = cu0 + (p.x - x0) * rim, base_v + (p.y - y0) * rim + (0.0 if n.z > 0 else d * rim + m)
            lp_[uv].uv = ((ox + u) / R, (oy + v) / R)
    bm.to_mesh(me); bm.free()
    return dict(spine_px=w_s, spine_px_per_mm=ds / 1000, cover_px_per_mm=dc / 1000)


def inner_cull(ob):
    """Book shell (solidified): drop the inner skin of the boards / spine = faces whose normal points toward the middle of the
    hollow (cross-section centroid), keep outer faces and the thin rims."""
    me = ob.data
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]
    cx, cy = (min(xs) + max(xs)) / 2, max(ys) / 2
    bm = bmesh.new(); bm.from_mesh(me)
    bad = []
    for f in bm.faces:
        n = f.normal
        nxy = (n.x * n.x + n.y * n.y) ** 0.5
        if nxy < 0.35:
            continue
        c = f.calc_center_median()
        dx, dy = cx - c.x, cy - c.y
        dl = (dx * dx + dy * dy) ** 0.5 or 1e-9
        if (n.x * dx + n.y * dy) / (nxy * dl) > 0.25:
            bad.append(f)
    bmesh.ops.delete(bm, geom=bad, context='FACES')
    bm.to_mesh(me); bm.free()
    return len(bad)


PORTRAIT = dict(hfov=19.5, shift_x=0.08, shift_y=-0.33)


def set_portrait_cam(cam):
    """Same eye point + yaw as the hero camera, narrow and tall (9:16), books of the trio centred."""
    cd = cam.data
    cd.sensor_fit = 'HORIZONTAL'; cd.sensor_width = 36.0
    cd.lens = 36.0 / (2 * math.tan(math.radians(PORTRAIT['hfov'] / 2)))
    cd.shift_x = PORTRAIT['shift_x']; cd.shift_y = PORTRAIT['shift_y']
    return cam
