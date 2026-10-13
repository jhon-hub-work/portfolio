"""Shared helpers for build_scene.py (Blender 5.2, run headless)."""
import bpy, bmesh, math, os, random
from mathutils import Vector, Matrix, Euler

ROOT = r"D:\Work\Claude\portfolio\library"
ASSETS = os.path.join(ROOT, "assets_src")
BLEND_DIR = os.path.join(ROOT, "blender")


def srgb(r, g, b):
    """0-255 sRGB -> linear RGBA tuple."""
    f = lambda c: ((c / 255 / 12.92) if c / 255 <= 0.04045 else (((c / 255) + 0.055) / 1.055) ** 2.4)
    return (f(r), f(g), f(b), 1.0)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def link(obj, coll=None):
    (coll or bpy.context.scene.collection).objects.link(obj)
    return obj


def collection(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    p = parent or bpy.context.scene.collection
    if c.name not in [x.name for x in p.children]:
        p.children.link(c)
    return c


def mesh_obj(name, bm, coll=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    link(ob, coll)
    return ob


def box_bm(sx, sy, sz, center=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * sx + center[0], v.co.y * sy + center[1], v.co.z * sz + center[2]))
    return bm


def add_bevel(ob, width=0.003, segments=2, angle=40):
    m = ob.modifiers.new("Bevel", 'BEVEL')
    m.width = width
    m.segments = segments
    m.limit_method = 'ANGLE'
    m.angle_limit = math.radians(angle)
    return m


def smart_uv(ob, margin=0.02):
    """Non-overlapping UV atlas on one object (bake friendly)."""
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')


# ---------------------------------------------------------------- materials
class MB:
    """Tiny node-material builder."""

    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.n = self.nt.nodes
        self.l = self.nt.links
        self.n.clear()
        self.out = self.n.new('ShaderNodeOutputMaterial')
        self.out.location = (1600, 0)

    def node(self, typ, x=0, y=0, **props):
        nd = self.n.new(typ)
        nd.location = (x, y)
        for k, v in props.items():
            setattr(nd, k, v)
        return nd

    def link(self, a, ao, b, bi):
        so = a.outputs[ao] if not hasattr(ao, 'bl_idname') else ao
        si = b.inputs[bi] if not hasattr(bi, 'bl_idname') else bi
        self.l.new(so, si)

    def set(self, nd, name, val):
        nd.inputs[name].default_value = val

    def img(self, path, colorspace='sRGB', box=True, coords=None, scale=1.0, x=0, y=0, ext='REPEAT'):
        t = self.node('ShaderNodeTexImage', x, y)
        im = bpy.data.images.load(path, check_existing=True)
        im.colorspace_settings.name = colorspace
        t.image = im
        t.extension = ext
        if box:
            t.projection = 'BOX'
            t.projection_blend = 0.25
        mp = self.node('ShaderNodeMapping', x - 400, y)
        mp.inputs['Scale'].default_value = (scale, scale, scale) if not isinstance(scale, (tuple, list)) else scale
        if coords is None:
            coords = self.node('ShaderNodeTexCoord', x - 800, y)
            self.link(coords, 'Object', mp, 'Vector')
        else:
            self.link(coords[0], coords[1], mp, 'Vector')
        self.link(mp, 'Vector', t, 'Vector')
        return t

    def _feed(self, nd, key, v):
        sock = nd.inputs[key]
        if isinstance(v, tuple) and len(v) == 2 and hasattr(v[0], 'bl_idname'):
            self.l.new(v[0].outputs[v[1]], sock)
        elif v is not None:
            sock.default_value = v

    def mix(self, blend, A, B, fac=1.0, x=0, y=0):
        """Colour mix node. A/B: (node, out) tuples or colour values. Returns (node, 2) output ref."""
        nd = self.node('ShaderNodeMix', x, y, data_type='RGBA', blend_type=blend)
        self._feed(nd, 0, fac)
        self._feed(nd, 6, A if not isinstance(A, tuple) or len(A) != 3 else (*A, 1))
        self._feed(nd, 7, B if not isinstance(B, tuple) or len(B) != 3 else (*B, 1))
        return (nd, 2)

    def mapr(self, val, fmin=0, fmax=1, tmin=0, tmax=1, x=0, y=0, clamp=True):
        nd = self.node('ShaderNodeMapRange', x, y)
        nd.clamp = clamp
        self._feed(nd, 'Value', val)
        for k, v in (('From Min', fmin), ('From Max', fmax), ('To Min', tmin), ('To Max', tmax)):
            nd.inputs[k].default_value = v
        return (nd, 0)

    def math(self, op, a, b=None, x=0, y=0, clamp=False):
        nd = self.node('ShaderNodeMath', x, y, operation=op)
        nd.use_clamp = clamp
        self._feed(nd, 0, a)
        if b is not None:
            self._feed(nd, 1, b)
        return (nd, 0)

    def finish(self, shader, disp=None):
        self.link(shader, 0, self.out, 'Surface')
        return self.m


def tex_path(slug, kind):
    d = os.path.join(ASSETS, slug)
    for f in os.listdir(d):
        if f.lower().endswith(("_" + kind + "_2k.jpg", "_" + kind + "_2k.png")):
            return os.path.join(d, f)
    raise FileNotFoundError(slug + kind)


def rnd(seed):
    return random.Random(seed)
