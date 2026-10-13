"""V2 port of b_physics.py (same method, V2 book geometry / neighbours / cache). Called from v2_anim.build_animation.

Grab for the hero books (green or blue) and red's fall.

Hand: fingers are IK by construction. Empties sit ON the book faces and are children of the book: index pad on the
head (rolls over the front top edge), thumb pad on the left face, middle / ring / pinky pads on the right face.
Each finger's distal bone gets an IK constraint (chain 3) with a pole target behind the finger. The wrist is keyed:
reach, then a grip placement (GRIP_OFF, found by grip_search). The IK is baked to keys afterwards.
Book: pivots on its tail by TILT; the empties follow it. From grip-closed (T_GRIP) the book is Child Of the hand bone
(inverse set on that frame) and rides on the hand: lift, then slide out.

Red: 2D rigid-body integration in the x-z plane (box corners in 3D, yaw kept), keyed. Blue's left face and green's
left face act as walls while they cover red's corners. Blue's wall is released as blue slides out. The landing frame
(first impact on green) is recorded for the thud.
"""
import bpy, math, os, json
import numpy as np
from mathutils import Vector, Matrix, Euler
import v2_cfg as C2
BOOKS = C2.HERO                      # t, h, d per hero book (V2: slimmer than V1)
BLEND_DIR = C2.BLENDER

T_TAP, T_HOOK, T_THUMB0, T_GRIP = 70, 94, 116, 132
T_END_RED = 228
TILT = math.radians(float(os.environ.get('V2_TILT', '7.0')))   # V1: 5.5 deg (1.7 cm of headroom). V2 compartments are 38 cm high: more tilt = the head stands further out of the packed shelf, room for the fingers
GAP = 0.0005                      # contact gap target (0.5 mm)
R_PAD = 0.008                     # finger radius: bone tail sits this far above the pad surface
R_FING = 0.0104                   # fingers on the right face: 2.4 mm clearance (the finger sides and nails reach 1.7 mm in)
# calibration of the IK targets against the baked pads (metres, from check_physics gaps; sign: + moves away from the surface)
CAL = {'index': -0.0029, 'thumb': +0.0016, 'pinky': -0.0048}
HAND_SCALE = 1.354
IDX_Y = 0.022                     # index pad on the head, ~2.5 cm behind the spine (book origin sits at the spine, depth is +y)
# (book-local y, z offset from the head) of the thumb / finger pads
GRIP_YZ = {'thumb': (0.018, -0.050), 'middle': (0.014, -0.030), 'ring': (0.028, -0.055), 'pinky': (0.042, -0.080)}
PARTS = ('index', 'thumb', 'middle', 'ring', 'pinky')
# Natural grip (Jhon: index arcs over the top, thumb on the left, the rest on the right). Thumb and fingers are posed
# FK from the master hook pose (fitted to the reference) into this grip, so the hand always keeps a human shape;
# only the index uses IK (its pad stays on the head). The wrist is then placed by grip_search.
GRIP_FK = {'index.01': dict(x=14, z=-6), 'index.02': dict(x=58), 'index.03': dict(x=42),   # arched hook over the head
           'thumb.01': dict(x=36, z=34), 'thumb.02': dict(x=28), 'thumb.03': dict(x=20),
           'middle.01': dict(x=38), 'middle.02': dict(x=52), 'middle.03': dict(x=30),
           'ring.01': dict(x=44), 'ring.02': dict(x=58), 'ring.03': dict(x=32),
           'pinky.01': dict(x=50), 'pinky.02': dict(x=60), 'pinky.03': dict(x=34)}
GRIP_FK['hand'] = dict(x=-19.2, y=-12.0, z=22.4)    # = b_hand.POSE['hand']: the wrist is part of the grip search in V2
IK_PARTS = ()   # all FK: IK straightened the index (Jhon: "the index finger became flat")
TIP = {'index': 'index.03', 'thumb': 'thumb.03', 'middle': 'middle.03', 'ring': 'ring.03', 'pinky': 'pinky.03'}
CHAIN = {'index': ['index.01', 'index.02', 'index.03'], 'thumb': ['thumb.01', 'thumb.02', 'thumb.03'],
         'middle': ['middle.01', 'middle.02', 'middle.03'], 'ring': ['ring.01', 'ring.02', 'ring.03'],
         'pinky': ['pinky.01', 'pinky.02', 'pinky.03']}
CACHE = os.environ.get('V2_CACHE') or os.path.join(C2.V2, 'cache_v2')
V1_CACHE = os.path.join(BLEND_DIR, 'cache_physics')   # V1 green finger shape (approved) seeds the V2 search
# hand-posed wrist at grip (world loc / euler of HandRig), per mode; written by pose_wrist tooling
_ga = os.path.join(CACHE, 'grip_abs.json')
GRIP_ABS = json.load(open(_ga)) if os.path.exists(_ga) else {}


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / float(b - a)))
    return t * t * (3 - 2 * t)


def rot3(e):
    """Blender Euler XYZ (radians) -> 3x3 (Rz @ Ry @ Rx)."""
    ax, ay, az = e
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def rotx4(a):
    M = np.eye(4); M[1, 1] = math.cos(a); M[1, 2] = -math.sin(a); M[2, 1] = math.sin(a); M[2, 2] = math.cos(a)
    return M


TILT_EFF = TILT          # per book (set in build_grab): the leaning red book isn't tipped, it's lifted off its corner


def tilt_angle(f):
    return TILT_EFF * smooth(T_HOOK, 118, f)


def head_disp(theta, h):
    A = np.array([0.0, 0.02, h])
    return rotx4(theta)[:3, :3] @ A - A


# ---------------------------------------------------------------- targets on the book (book-local, metres)
def index_path(f, h):
    """Index pad target: hover 6 mm off the spine, tap at T_TAP, roll over the front top edge, then the head."""
    keys = [(0, (0, -(0.006 + R_PAD), 0.2155)), (68, (0, -(0.006 + R_PAD), 0.2155)), (T_TAP, (0, -R_PAD, 0.2155)),
            (72, (0, -R_PAD, 0.2155)), (78, (0, -R_PAD - 0.003, 0.245)), (86, (0, -R_PAD - 0.005, h - 0.001)),
            (94, (0, IDX_Y, h + R_PAD + CAL['index'])), (999, (0, IDX_Y, h + R_PAD + CAL['index']))]
    fs = [k[0] for k in keys]
    return np.array([np.interp(f, fs, [k[1][i] for k in keys]) for i in range(3)])


def finger_target(part, spec, f, mode='green'):
    h, t = spec['h'], spec['t']
    if part == 'index':
        return index_path(f, h)
    # Jhon's grip: index arcs over the head, thumb on the left cover, other fingers on the right cover,
    # all near the top-front corner that the tilt pushes out (a real hand can't reach deep between books)
    y, dz = GRIP_YZ[part]
    if part == 'thumb':
        return np.array([-t / 2 - R_PAD + CAL['thumb'], y, h + dz])
    return np.array([t / 2 + R_FING + CAL.get(part, 0.0), y, h + dz])


def finger_pole(part, spec, f):
    """Pole sits on the dorsal side (away from the book): the knuckles bend away from the surface."""
    h, t = spec['h'], spec['t']
    if part == 'index':
        return np.array([0.0, -0.02, h + 0.06])
    n = np.array([-1.0, 0, 0]) if part == 'thumb' else np.array([1.0, 0, 0])
    return finger_target(part, spec, f) + n * 0.05


# ---------------------------------------------------------------- hand rig: distal pads (subdivided rest mesh)
class Rig:
    """Rest-pose indices of the fingertip pads (palm side, plus lateral faces for the fingers)."""

    def __init__(self, ao, ob):
        arm = ao.data
        self.names = [b.name for b in arm.bones]
        self.ix = {n: i for i, n in enumerate(self.names)}
        self.head = [np.array(b.head_local, float) for b in arm.bones]
        self.tail = [np.array(b.tail_local, float) for b in arm.bones]
        self.V, self.W = self._subdivided(ob)
        self.pads = self._pads()

    def _subdivided(self, ob):
        """Subsurf(1) on a copy of the rest mesh with its weights: what Blender evaluates when Subsurf is first."""
        me = ob.data.copy()
        tmp = bpy.data.objects.new('_skin_sub', me)
        for g in ob.vertex_groups:
            tmp.vertex_groups.new(name=g.name)
        bpy.context.scene.collection.objects.link(tmp)
        m = tmp.modifiers.new('Subsurf', 'SUBSURF'); m.levels = 1; m.render_levels = 1
        ev = tmp.evaluated_get(bpy.context.evaluated_depsgraph_get())
        me2 = ev.to_mesh()
        V = np.array([v.co for v in me2.vertices], float)
        W = np.zeros((len(V), len(self.names)))
        for v in me2.vertices:
            for g in v.groups:
                W[v.index, self.ix[tmp.vertex_groups[g.group].name]] = g.weight
        ev.to_mesh_clear()
        bpy.data.objects.remove(tmp); bpy.data.meshes.remove(me)
        W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
        return V, W

    def _pads(self):
        out = {}
        for part in PARTS:
            i = self.ix[TIP[part]]
            h, t = self.head[i], self.tail[i]
            d = t - h
            s = ((self.V - h) @ d) / (d @ d)
            rad = self.V - (h + s[:, None] * d)
            side = 0.0015 if part in ('index', 'thumb') else -0.003   # palm side; fingers also take their lateral faces
            m = (self.W[:, i] >= (0.1 if part == 'pinky' else 0.5)) & (s >= 0.45) & (s <= 1.3) & (rad[:, 1] > side)
            out[part] = np.where(m)[0]
        return out


# ---------------------------------------------------------------- keys
APPROACH = {'blue': np.array([0.0, -0.05, 0.0]), 'green': np.zeros(3), 'red': np.zeros(3)}   # blue: come in in front of green
BOOK_R = np.eye(3)        # rotation of the grabbed book at rest (red leans); set in build_grab
PULL_Y = 0.245            # straight pull distance; set per book in build_grab (depth + recess + margin)
LIFT, AWAY = 0.002, 0.0
RED_APPROACH_DEG = float(os.environ.get("RED_YAW", "-55"))   # with red at RED_Y 0.035: front-right approach, arm clear of the books
R_APP = np.eye(3)         # approach rotation (world z): red sits deeper, so the arm comes in from the front, not the side


def key_root(ao, S0loc, S0eul, h, grip_off, end, mode='green'):
    import v2_anim as A
    ao.rotation_mode = 'XYZ'
    for f in range(1, end + 1):
        if f <= T_HOOK:
            loc = S0loc + R_APP @ np.array(A.root_offset(f), float)
            loc = loc + R_APP @ APPROACH[mode] * smooth(14, 56, f) * (1 - smooth(80, T_HOOK, f))
            eul = S0eul
        elif f <= T_GRIP:
            k = smooth(T_HOOK, T_GRIP, f)
            if GRIP_ABS.get(mode):
                L1, E1 = np.array(GRIP_ABS[mode]['loc']), np.array(GRIP_ABS[mode]['eul'])
                L0 = S0loc + BOOK_R @ head_disp(tilt_angle(f), h)
                loc = L0 * (1 - k) + L1 * k
                eul = S0eul + (E1 - S0eul) * k
            else:
                loc = S0loc + BOOK_R @ head_disp(tilt_angle(f), h) + grip_off[:3] * k
                eul = S0eul + grip_off[3:] * k
        else:
            loc = None
        if loc is not None:
            ao.location = Vector(loc); ao.rotation_euler = Euler(eul, 'XYZ')
            ao.keyframe_insert('location', frame=f); ao.keyframe_insert('rotation_euler', frame=f)


def key_pose(ao, end_f):
    import v2_anim as A
    bones = {}
    for f in range(1, end_f + 1):
        pose = A.pose_at(f)
        for bn, v in pose.items():
            pb = ao.pose.bones[bn]
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = Euler((math.radians(v['x']), math.radians(v['y']), math.radians(v['z'])), 'XYZ')
            pb.keyframe_insert('rotation_euler', frame=f)
            bones[bn] = 1
    return list(bones)


def key_grip_fk(ao):
    """Blend thumb / middle / ring / pinky from the hook pose into GRIP_FK over the grip window."""
    import v2_anim as A
    for f in range(78, T_GRIP + 1):                     # from the end of the "thinking" beat
        k = smooth(78, 102, f)
        base = A.pose_at(min(f, 77.99))      # blend straight from the "thinking" pose: skips the knotted hook pose
        for bn, g in GRIP_FK.items():
            b0 = base.get(bn, {})
            pb = ao.pose.bones[bn]
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = Euler(tuple(math.radians(b0.get(ax, 0.0) * (1 - k) + g.get(ax, 0.0) * k) for ax in 'xyz'), 'XYZ')
            pb.keyframe_insert('rotation_euler', frame=f)


def key_book(book, p0, end_f):
    book.rotation_mode = 'XYZ'
    r0 = tuple(book.rotation_euler)          # keep the rest rotation (red leans); tilt about the book's own x
    for f in range(1, end_f + 1):
        book.location = Vector(p0); book.rotation_euler = Euler((r0[0] + tilt_angle(f), r0[1], r0[2]), 'XYZ')
        book.keyframe_insert('location', frame=f); book.keyframe_insert('rotation_euler', frame=f)


# ---------------------------------------------------------------- IK by construction
def setup_ik(ao, book, spec, coll, mode='green'):
    h = spec['h']
    empt, poles = {}, {}
    for part in PARTS:
        for store, pre in ((empt, 'IK_'), (poles, 'POLE_')):
            e = bpy.data.objects.new(pre + part, None)
            e.empty_display_type = 'PLAIN_AXES'; e.empty_display_size = 0.004
            coll.objects.link(e)
            e.parent = book; e.matrix_parent_inverse = Matrix.Identity(4)
            store[part] = e
    for f in range(56, T_GRIP + 1):
        p = index_path(f, h)
        empt['index'].location = Vector(p); empt['index'].keyframe_insert('location', frame=f)
    for part in PARTS:
        if part != 'index':          # thumb / fingers hover 2.5 cm off their face, then close onto it
            # hover outward for green (open space on the right); no hover for blue (green stands in the gap)
            n = np.array([-1.0, 0, 0]) if part == 'thumb' else np.array([1.0, 0, 0])
            hover = 0.025 if (part == 'thumb' or mode == 'green') else 0.0
            for f in range(86, T_GRIP + 1):
                off = hover * (1 - smooth(96, T_GRIP, f))
                empt[part].location = Vector(finger_target(part, spec, f, mode) + n * off)
                empt[part].keyframe_insert('location', frame=f)
        poles[part].location = Vector(finger_pole(part, spec, 1)); poles[part].keyframe_insert('location', frame=1)
    for part in IK_PARTS:
        pb = ao.pose.bones[TIP[part]]
        con = pb.constraints.new('IK')
        con.target = empt[part]; con.subtarget = ''
        con.chain_count = 3; con.use_tail = True; con.iterations = 500; con.use_stretch = False
        con.pole_target = poles[part]; con.pole_angle = 0.0
        if part == 'index':
            con.influence = 0.0; con.keyframe_insert('influence', frame=56)
            con.influence = 1.0; con.keyframe_insert('influence', frame=60)
        else:
            con.influence = 0.0; con.keyframe_insert('influence', frame=86)
            con.influence = 1.0; con.keyframe_insert('influence', frame=116)
    return empt, poles


def grip_search(ao, book, rig, spec, S0loc, S0eul, end_f):
    """Search the wrist placement at grip: fingers are IK, so only the hand root moves. Cost = pad gaps + penetration."""
    h = spec['h']
    scene = bpy.context.scene
    scene.frame_set(T_GRIP)
    bpy.context.view_layer.update()
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    bk = book.evaluated_get(dg)
    me = bk.to_mesh()
    Vb = np.array([np.array(bk.matrix_world @ v.co) for v in me.vertices])
    tris = [tuple(p.vertices[:]) for p in me.polygons]
    tree = BVHTree.FromPolygons([Vector(v) for v in Vb], tris)
    bk.to_mesh_clear()
    hand = bpy.data.objects['Hand']

    def evaluate(delta):
        ao.location = Vector(S0loc + delta[:3]); ao.rotation_euler = Euler(S0eul + delta[3:], 'XYZ')
        for _ in range(6):
            bpy.context.view_layer.update()
        dg2 = bpy.context.evaluated_depsgraph_get()
        ev = hand.evaluated_get(dg2)
        mh = ev.to_mesh()
        P = np.array([np.array(ev.matrix_world @ v.co) for v in mh.vertices])
        ev.to_mesh_clear()
        cost, gaps = 0.0, {}
        for part in PARTS:
            pts = P[rig.pads[part]]
            d = min(tree.find_nearest(Vector(p))[3] for p in pts)
            gaps[part] = d * 1000.0
            cost += (d - GAP) ** 2 * 1e6 * (4.0 if part == 'index' else 1.0)
        pen = 0.0
        for p in P[::3]:
            loc, nrm, idx, dist = tree.find_nearest(Vector(p))
            if loc is not None and (Vector(p) - loc).dot(nrm) < 0:
                pen = max(pen, -(Vector(p) - loc).dot(nrm))
        cost += (pen * 1000.0) ** 2
        return cost, gaps, pen * 1000.0

    x = np.zeros(6)
    steps = np.array([0.01, 0.01, 0.01, 0.05, 0.05, 0.05])
    best, gaps, pen = evaluate(x)
    n = 0
    while n < 500 and steps.max() > 0.002:
        improved = False
        for i in range(6):
            for sgn in (1, -1):
                y = x.copy(); y[i] += sgn * steps[i]
                c, g, p = evaluate(y); n += 1
                if c < best:
                    best, x, gaps, pen = c, y, g, p; improved = True
        if not improved:
            steps *= 0.5
    print('GRIP search evals %d cost %.2f pen %.2f mm gaps %s delta %s' % (n, best, pen, {k: round(v, 2) for k, v in gaps.items()}, np.round(x, 4)))
    return x


def smooth_curves(ao, last, sigma=1.6):
    """Gaussian-smooth the rig's per-frame keys (root + every bone) up to `last`: removes the frame-to-frame jitter
    the IK bake and the stitched reference curves leave. First and last keys are pinned."""
    act = ao.animation_data.action
    r = int(3 * sigma); w = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); w /= w.sum()
    fcs = act.fcurves if hasattr(act, 'fcurves') else [fc for lay in act.layers for st in lay.strips for cb in st.channelbags for fc in cb.fcurves]
    for fc in fcs:
        kps = [k for k in fc.keyframe_points if k.co[0] <= last]
        if len(kps) < 2 * r + 3:
            continue
        v = np.array([k.co[1] for k in kps])
        vp = np.pad(v, r, mode='edge')
        sm = np.convolve(vp, w, mode='valid')
        sm[0], sm[-1] = v[0], v[-1]
        for k, y in zip(kps, sm):
            k.co[1] = y; k.handle_left[1] = y; k.handle_right[1] = y
            k.interpolation = 'LINEAR'
        fc.update()


# pad targets in book-local coords (origin at the spine, depth +y, z up): (x, y, z) builders from (t, h)
PAD_TARGET = {
    'index':  lambda t, h: (0.0, 0.018, h + 0.003),          # pad ON the head, ~2 cm behind the spine
    'thumb':  lambda t, h: (-t / 2 + 0.008, -0.010, h - 0.070), # left edge of the spine front (pinch), as in the master
    'middle': lambda t, h: (t / 2 + 0.003, 0.012, h - 0.040),   # right cover, near the front
    'ring':   lambda t, h: (t / 2 + 0.003, float(os.environ.get('V2_RING_Y', '0.020')), h - 0.066),   # V1 0.030: V2 neighbours are flush
}
PAD_W = {'index': 4.0, 'thumb': float(os.environ.get('V2_WTHUMB', '6.0')), 'middle': 1.5, 'ring': 1.0}   # V1 thumb 2.0
FINGER_DOF = [('index.01', 'x'), ('index.02', 'x'), ('index.03', 'x'), ('thumb.01', 'x'), ('thumb.01', 'z'), ('thumb.02', 'x'),
              ('middle.01', 'x'), ('middle.02', 'x'), ('ring.01', 'x'), ('ring.02', 'x'), ('pinky.02', 'x'),
              # V2 additions (appended: the 17-long V1 vector pads with zeros): thumb tip, thumb twist, wrist flex / deviation
              ('thumb.03', 'x'), ('thumb.01', 'y'), ('hand', 'x'), ('hand', 'z'), ('thumb.02', 'z'), ('thumb.03', 'z'), ('hand', 'y')]
DOF_W = np.array([1.0] * 11 + [1.0, 1.0, 15.0, 15.0, 1.0, 1.0, 15.0])      # relative weight of the 'stay near the natural pose' term (wrist: much stiffer)


def grip_search_box(ao, book, rig, spec, S0loc, S0eul, mode):
    """Wrist (6 dof) + a few finger flex offsets so the pads land on their targets with NO vertex inside the book.
    The book is treated as its exact box (x +-t/2, y -0.003..d, z 0..h) in its own frame, so 'inside' is exact."""
    scene = bpy.context.scene
    scene.frame_set(T_GRIP); bpy.context.view_layer.update()
    hand = bpy.data.objects['Hand']
    t, h, d = spec['t'], spec['h'], spec['d']
    Mi = np.array(book.matrix_world.inverted())
    tg = {k: np.array(f(t, h)) for k, f in PAD_TARGET.items()}
    pad_w = dict(PAD_W)
    if mode in ('blue', 'red'):
        # blue: green stands 23 mm to the right; red: its top-right edge rests on blue. No room for fingers on the
        # right cover in either case. Pinch the spine instead:
        # thumb on its left edge, middle on its right edge, index over the head; ring/pinky just curl.
        tg['middle'] = np.array((t / 2 - 0.008, -0.010, h - 0.060))
        pad_w['ring'] = 0.0
    import v2_collide as C
    bxs = C.boxes()
    bb = np.array([list(c) for c in book.bound_box]); blo, bhi = bb.min(0), bb.max(0)
    R_b = C.arc_radius(bhi[0] - blo[0])                         # the book's real rounded spine
    WCF = [3.0]                                                  # contact weight (raised in the final refinement)
    W_S, W_SIDE = float(os.environ.get('V2_WSOFT', '0.06')), 6.0
    pinch = mode in ('blue', 'red')
    up = bpy.data.objects.get('Plank_Up')
    shelf_z = min((up.matrix_world @ Vector(c)).z for c in up.bound_box) if up else 9.0
    base = {bn: tuple(ao.pose.bones[bn].rotation_euler) for bn, _ in FINGER_DOF}

    L0 = S0loc + BOOK_R @ head_disp(tilt_angle(T_GRIP), h)      # same base as key_root at the grip frame

    def apply(x):
        ao.location = Vector(L0 + x[:3]); ao.rotation_euler = Euler(S0eul + x[3:6], 'XYZ')
        for i, (bn, ax) in enumerate(FINGER_DOF):
            e = list(base[bn]); e['xyz'.index(ax)] += math.radians(x[6 + i]); ao.pose.bones[bn].rotation_euler = Euler(e, 'XYZ')
        bpy.context.view_layer.update()

    def evaluate(x):
        apply(x)
        dg = bpy.context.evaluated_depsgraph_get(); ev = hand.evaluated_get(dg); me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        Mw = np.array(ev.matrix_world); M = Mi @ Mw; ev.to_mesh_clear()
        P = co @ M[:3, :3].T + M[:3, 3]
        zw = co @ Mw[2, :3] + Mw[2, 3]                             # world z: stay under the upper shelf
        over = zw - (shelf_z - 0.004)
        cost, gaps = 0.0, {}
        for part, w in pad_w.items():
            if w == 0:
                continue
            Pp = P[rig.pads[part]]
            gap = -float(C.depth(Pp, blo, bhi, R_b).max()) * 1000.0          # mm from the nearest pad vertex to the book surface (+ outside)
            c = Pp.mean(0); e = np.linalg.norm(c - tg[part]) * 1000.0
            gaps[part] = gap
            cost += w * WCF[0] * max(gap - 0.4, 0.0) ** 2 + w * W_S * e ** 2     # touch the book (anywhere on its side), softly near the target spot
            # right side of the book: thumb left, fingers right, index on the head
            if part == 'thumb':
                viol = c[0] - (blo[0] + (0.012 if pinch else float(os.environ.get('V2_THUMB_SIDE', '0.014'))))
            elif part in ('middle', 'ring'):
                viol = (bhi[0] - (0.012 if pinch else 0.004)) - c[0]
            else:
                viol = (h - 0.002) - c[2]
            cost += w * W_SIDE * (max(viol, 0.0) * 1000.0) ** 2
        # exact box test against EVERY nearby book (grabbed one, its neighbours), nails included
        Pw = C.hand_points()
        deep, npen_, _ = C.penetration(Pw, bxs)
        pm = deep * 1000
        pen = np.zeros(npen_)
        cost += 50 * (pm ** 2) + 2 * npen_
        ov = over[over > 0]
        cost += 50 * ((ov.max() * 1000) ** 2 if len(ov) else 0.0) + 2 * len(ov)
        # arched index (Jhon: not flat): PIP well above the head, DIP above it, pad on the head
        Mrig = Mi @ np.array(ao.matrix_world)
        for bn, lift in (('index.02', 0.008), ('index.03', 0.004)):
            zb = (Mrig @ np.append(np.array(ao.pose.bones[bn].head), 1.0))[2]
            short = (h + lift) - zb
            if short > 0:
                cost += 4 * (short * 1000) ** 2
        x6 = x[6:] - REG; cost += ({'green': 0.02, 'blue': 0.6, 'red': 0.12}[mode]) * float((DOF_W * x6 ** 2).sum())   # stay near the natural / approved pose
        return cost, gaps, pm, len(pen)

    x = np.zeros(6 + len(FINGER_DOF))
    REG = np.zeros(len(FINGER_DOF))
    gpath = os.path.join(CACHE, 'gripbox_%s.json' % mode)
    if os.path.exists(gpath) and len(json.load(open(gpath))['x']) == 6 + len(FINGER_DOF):
        x = np.array(json.load(open(gpath))['x'])
    elif mode == 'green' and os.path.exists(os.path.join(V1_CACHE, 'gripbox_green.json')):
        x = np.array(json.load(open(os.path.join(V1_CACHE, 'gripbox_green.json')))['x'])   # approved V1 grip: start the V2 search from it
        x = np.concatenate([x, np.zeros(6 + len(FINGER_DOF) - len(x))])
    steps = np.array([0.01] * 3 + [0.06] * 3 + [8.0] * len(FINGER_DOF))
    # the green hand shape is the one Jhon approved: other books reuse its finger pose and only place the wrist
    gg = os.path.join(CACHE, 'gripbox_green.json')
    if mode != 'green' and os.path.exists(gg):
        xg = np.array(json.load(open(gg))['x'])
        if len(xg) == len(x):
            x[6:] = xg[6:]
            if not os.path.exists(gpath) and mode == 'blue':
                x[:6] = xg[:6]        # blue is green shifted sideways: start the wrist from the green solution too
            steps[6:] = 6.0 if mode == 'red' else 3.0   # small finger tweaks only (thicker / taller book), pulled back to green below
            REG[:] = xg[6:]
    # multi-start: the packed V2 neighbours make local minima (hand wedged into the books): try the start pose shifted
    # toward the front (-y) by a few cm too and keep the best cost
    starts = [x.copy()]
    if os.environ.get('V2_STARTS', '1') == '1':
        for dy in (-0.012, -0.024, -0.036):
            y0 = x.copy(); y0[1] += dy; starts.append(y0)
    steps0 = steps.copy()
    total = 0
    nmax = (4000 if mode == 'red' else 2500) // len(starts)
    cands = []
    for x0 in starts:
        x = x0.copy(); steps = steps0.copy()
        best, gaps, pm, npen = evaluate(x); n = 0
        while n < nmax and steps.max() > 0.0015:
            improved = False
            for i in range(len(x)):
                for sgn in (1, -1):
                    y = x.copy(); y[i] += sgn * steps[i]
                    c, g, p, k = evaluate(y); n += 1
                    if c < best:
                        best, x, gaps, pm, npen = c, y, g, p, k; improved = True
            if not improved:
                steps *= 0.5
        total += n
        cands.append((best, x.copy(), gaps, pm, npen))
        print('  start %d: cost %.1f pen %.2f mm gaps %s' % (len(cands), best, pm, {k: round(float(v), 1) for k, v in gaps.items()}), flush=True)
    best, x, gaps, pm, npen = min(cands, key=lambda c: c[0])
    n = total
    # refinement: same search, contact weight x4, small steps: pull the pads onto the book without letting anything in
    WCF[0] = 12.0
    steps = steps0 * 0.25
    best, gaps, pm, npen = evaluate(x); m = 0
    while m < 600 and steps.max() > 0.0015:
        improved = False
        for i in range(len(x)):
            for sgn in (1, -1):
                y = x.copy(); y[i] += sgn * steps[i]
                c, g, p, k = evaluate(y); m += 1
                if c < best:
                    best, x, gaps, pm, npen = c, y, g, p, k; improved = True
        if not improved:
            steps *= 0.5
    n += m
    print('  refined: cost %.1f pen %.2f mm gaps %s' % (best, pm, {k: round(float(v), 1) for k, v in gaps.items()}), flush=True)
    apply(x)
    print('GRIPBOX evals %d cost %.1f pen %.2f mm (%d verts) gaps %s x %s' % (n, best, pm, npen, {k: round(v, 1) for k, v in gaps.items()}, np.round(x, 3)))
    os.makedirs(CACHE, exist_ok=True)
    json.dump({'x': [float(v) for v in x]}, open(gpath, 'w'))
    # fold the finger offsets into the grip pose and re-key it
    for i, (bn, ax) in enumerate(FINGER_DOF):
        g = dict(GRIP_FK.get(bn, {})); g[ax] = g.get(ax, 0.0) + float(x[6 + i]); GRIP_FK[bn] = g
    key_grip_fk(ao)
    return x[:6]


def bake_ik(ao, frames):
    """Read the solved fingers at each frame, then remove the IK constraints and key the rotations."""
    scene = bpy.context.scene
    store = {}
    for f in frames:
        scene.frame_set(f)
        for _ in range(6):                       # Blender IK warm-starts from the last pose: settle it
            bpy.context.view_layer.update()
        for part in IK_PARTS:
            for bn in CHAIN[part]:
                pb = ao.pose.bones[bn]
                if pb.parent is None:
                    continue
                local = pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local
                basis = local.inverted() @ pb.parent.matrix.inverted() @ pb.matrix
                store[(bn, f)] = Matrix(basis.to_3x3()).normalized().to_euler('XYZ')
    for part in IK_PARTS:
        pb = ao.pose.bones[TIP[part]]
        for c in list(pb.constraints):
            if c.type == 'IK':
                pb.constraints.remove(c)
    for (bn, f), eu in store.items():
        pb = ao.pose.bones[bn]
        pb.rotation_mode = 'XYZ'
        pb.rotation_euler = eu
        pb.keyframe_insert('rotation_euler', frame=f)


# ---------------------------------------------------------------- red: 2D rigid body, keyed
def red_fall(red, spec, blue_y_offset, end_f, G):
    """Box corners in 3D, dynamics in the x-z plane. Walls: blue's left face (while it covers red) and green's left face.
    Penalty contacts with damping (zeta 0.6 -> restitution ~0.1), Coulomb friction (mu 0.6). Returns landing frame."""
    t, h, d = spec['t'], spec['h'], spec['d']
    yaw = float(red.rotation_euler[2])
    cen = np.array(red.location, float)
    th = float(red.rotation_euler[1])
    corners = np.array([[sx * t / 2, sy * d / 2, sz * h / 2] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
    m, g = 0.75, 9.81
    I = m * (t * t + h * h) / 12.0
    k = 2.0e5
    cd = 2 * 0.6 * math.sqrt(k * m)
    mu = 0.6
    dt = 1.0 / 24 / 400
    Xb, Xg = C2.BLUE_X0, C2.GREEN_X0
    sag = lambda k: 0.17 * C2.HERO[k]['t']                  # spine sagitta: the cover face starts this far behind the apex
    yb0 = C2.BLUE_Y + sag('Book1_Code'); blue_d = C2.HERO['Book1_Code']['d']     # blue span (cover, y) at rest
    ye0, ye1 = C2.GREEN_Y + sag('Book2_Moving'), C2.GREEN_Y + C2.HERO['Book2_Moving']['d']   # green span
    x, z, vx, vz, om = cen[0], cen[2], 0.0, 0.0, 0.0
    yc = cen[1]
    Rz = np.array([[math.cos(yaw), -math.sin(yaw), 0], [math.sin(yaw), math.cos(yaw), 0], [0, 0, 1]])
    out = {}
    land = None
    impact = 0.0
    for f in range(1, end_f + 1):
        dly = blue_y_offset(f)
        blue_on = dly is not None
        for _ in range(400):
            Ry = np.array([[math.cos(th), 0, math.sin(th)], [0, 1, 0], [-math.sin(th), 0, math.cos(th)]])
            R = Rz @ Ry
            r = corners @ R.T                              # world offsets from COM
            F = np.zeros(2); tau = 0.0
            hit_g = False
            for rk in r:
                Pz = z + rk[2]; Px = x + rk[0]; Py = yc + rk[1]
                vxk = vx + om * rk[2]; vzk = vz - om * rk[0]
                pen = 0.0005 - Pz                           # shelf (1 mm rest gap tolerance)
                if pen > 0:
                    Fn = max(0.0, k * pen - cd * vzk)
                    Ft = -mu * Fn * math.tanh(vxk / 0.003)
                    F += (Ft, Fn); tau += rk[2] * Ft - rk[0] * Fn
                    pass
                for wall_x, span, on in ((Xb, (yb0 + (dly or 0.0), yb0 + blue_d + (dly or 0.0)), blue_on),
                                         (Xg, (ye0, ye1), True)):
                    if not on or not (span[0] <= Py <= span[1]) or Pz > 0.31:
                        continue
                    pen_w = Px - (wall_x - 0.0015)
                    if pen_w > 0:
                        Fx = min(0.0, -k * pen_w - cd * vxk)
                        Fz = -mu * abs(Fx) * math.tanh(vzk / 0.003)
                        F += (Fx, Fz); tau += rk[2] * Fx - rk[0] * Fz
                        if wall_x == Xg:
                            hit_g = True
                            if land is None and vxk > 0.02:
                                impact = max(impact, vxk)
            ax = F[0] / m; az = F[1] / m - g; al = tau / I
            vx += ax * dt; vz += az * dt; om += al * dt
            x += vx * dt; z += vz * dt; th += om * dt
            if hit_g and land is None and impact > 0.02:
                land = f
        out[f] = (x, z, th)
    return out, land


def key_red(red, out, yc, yaw):
    red.rotation_mode = 'XYZ'
    for f, (x, z, th) in out.items():
        red.location = Vector((x, yc, z)); red.rotation_euler = Euler((0.0, th, yaw), 'XYZ')
        red.keyframe_insert('location', frame=f); red.keyframe_insert('rotation_euler', frame=f)


def pull_offset(f):
    """Hand (and book) offset after grip. Straight out along -y until the whole book is clear of its neighbours and the
    upper shelf (no sideways or upward drift while any part of it is still between them); then drift left/up to stay
    in frame. Lift a few mm first so it doesn't scrape the shelf."""
    lift = LIFT * smooth(T_GRIP, T_GRIP + 12, f)           # just off the shelf (blue has ~2 cm headroom)
    away = AWAY * smooth(T_GRIP, T_GRIP + 12, f)           # red: ease off blue's face before sliding along it
    y = -PULL_Y * smooth(T_GRIP + 6, T_GRIP + 50, f)         # depth + recess + margin: fully out by T_GRIP + 50
    v = smooth(T_GRIP + 46, T_GRIP + 72, f)                   # only once it's out
    return (away - 0.12 * v, y, lift + 0.03 * v)


# ---------------------------------------------------------------- entry point
def build_grab(hand, books, mode, scene):
    import v2_anim as A
    bpy.context.view_layer.update()
    ao = hand['rig']
    global BOOK_R, PULL_Y, TILT_EFF, LIFT, AWAY, R_APP
    key = {'green': 'Book2_Moving', 'blue': 'Book1_Code', 'red': 'Book3_Untold'}[mode]
    book = books[key]
    red = books['Book3_Untold']
    end = A.F_END[mode]
    spec = BOOKS[key]
    S0 = ao.matrix_world.copy()
    if mode == 'blue':   # same grab pose, moved onto the blue spine (8.7 cm left, 1.2 cm taller)
        from mathutils import Matrix as _M
        S0 = _M.Translation(Vector((C2.BLUE_X0 + BOOKS['Book1_Code']['t'] / 2 - (C2.GREEN_X0 + BOOKS['Book2_Moving']['t'] / 2), 0.0, BOOKS['Book1_Code']['h'] - BOOKS['Book2_Moving']['h']))) @ S0
    elif mode == 'red':
        # Start from the APPROVED green grip (hand relative to the tilted green book), carry it onto red's own frame
        # (red leans), and turn it about red's spine-top so the hand comes in from the front: red sits deeper and its
        # top edge rests on blue, so a hand from the side would pass through blue.
        from mathutils import Matrix as _M
        g = books['Book2_Moving']; hg = BOOKS['Book2_Moving']['h']
        dg_ = np.array(json.load(open(os.path.join(CACHE, 'grip_green.json')))['delta'])
        l0, r0_, sc0 = S0.decompose()
        e0 = np.array(r0_.to_euler('XYZ'))
        Rg = np.array(g.matrix_world.to_3x3().normalized())
        Lg = np.array(l0) + Rg @ head_disp(TILT, hg) + dg_[:3]
        Gm = _M.Translation(Vector(Lg)) @ Euler(tuple(e0 + dg_[3:]), 'XYZ').to_matrix().to_4x4() @ _M.Diagonal((*sc0, 1.0))
        Mg_t = g.matrix_world @ _M.Rotation(TILT, 4, 'X')
        yaw = math.radians(RED_APPROACH_DEG)
        Mr_y = book.matrix_world @ _M.Translation((0, 0, spec['h'])) @ _M.Rotation(yaw, 4, 'Z') @ _M.Translation((0, 0, -spec['h']))
        S0 = Mr_y @ Mg_t.inverted() @ Gm
        R_APP = np.array(_M.Rotation(yaw, 3, 'Z'))
    else:
        R_APP = np.eye(3)
    BOOK_R = np.array(book.matrix_world.to_3x3().normalized())
    PULL_Y = float(book.location[1]) + spec['d'] + 0.03
    TILT_EFF, LIFT, AWAY = (0.0, 0.005, -0.004) if mode == 'red' else (TILT, 0.002, 0.0)
    loc0, rot0, _ = S0.decompose()
    S0loc = np.array(loc0); S0eul = np.array(rot0.to_euler('XYZ'))
    p0 = np.array(book.location, float)
    rig = Rig(ao, hand['mesh'])
    gpath = os.path.join(CACHE, 'grip_%s.json' % mode)
    grip_off = np.zeros(6)
    if os.path.exists(gpath) and not os.environ.get('PHYS_SEARCH'):
        grip_off = np.array(json.load(open(gpath))['delta'])
        gb = os.path.join(CACHE, 'gripbox_%s.json' % mode)
        if os.path.exists(gb):
            xb = json.load(open(gb))['x']
            for i, (bn, ax) in enumerate(FINGER_DOF):
                g = dict(GRIP_FK.get(bn, {})); g[ax] = g.get(ax, 0.0) + float(xb[6 + i]); GRIP_FK[bn] = g
    key_root(ao, S0loc, S0eul, spec['h'], grip_off, T_GRIP, mode)
    key_pose(ao, T_GRIP)
    key_grip_fk(ao)
    key_book(book, p0, T_GRIP)
    coll = book.users_collection[0]
    setup_ik(ao, book, spec, coll, mode)
    if os.environ.get('PHYS_SEARCH') or not os.path.exists(gpath):
        scene.frame_set(T_GRIP)
        grip_off = grip_search_box(ao, book, rig, spec, S0loc, S0eul, mode)
        os.makedirs(CACHE, exist_ok=True)
        json.dump({'delta': [float(v) for v in grip_off]}, open(gpath, 'w'))
        key_root(ao, S0loc, S0eul, spec['h'], grip_off, T_GRIP, mode)
        if os.environ.get('GRAB_STOP') == 'search':
            scene.frame_set(T_GRIP)
            return dict(mode=mode, stop='search', grip_off=[round(float(v), 4) for v in grip_off])
    # V2: the V1 hook pose sits where V1's recessed neighbours left room; here it is moved BACK (toward the viewer) by BACK so
    # the reach / think / hook beats happen in free air in front of the packed shelf; the grip pose itself is unchanged
    # (grip_off compensates), the hand closes in on the book between the hook (f94) and the grip (f132).
    BACK = np.array([float(v) for v in os.environ.get('V2_BACK', '0,-0.045,0.012').split(',')])
    go = np.array(grip_off, float).copy(); go[:3] -= BACK
    key_root(ao, S0loc + BACK, S0eul, spec['h'], go, T_GRIP, mode)
    bake_ik(ao, range(1, T_GRIP + 1))
    smooth_curves(ao, T_GRIP)                 # smooth the nominal motion first; the resolve below keeps coherence
    # no finger or palm may pass through any book on the way in: per-frame collision resolve, then smooth
    import v2_collide as C
    open_pose = {bn: tuple(math.radians(A.REACH.get(bn, {}).get(ax, 0.0)) for ax in 'xyz') for bn in C.OPEN_BONES}
    t_idx = PAD_TARGET['index'](spec['t'], spec['h'])

    def index_target(f):
        if f < T_HOOK:
            return None
        return (np.array(book.matrix_world @ Vector(t_idx)), rig.pads['index'])
    rep = C.resolve(ao, list(range(14, T_GRIP)), open_pose, index_target) if not os.environ.get('V2_NORESOLVE') else [(1, 0.0, 0)]
    bad = [r for r in rep if r[1] > 1.0]
    print('RESOLVE worst %s, frames still > 1 mm: %d' % (max(rep, key=lambda r: r[1]), len(bad)))

    # grip closed: the book is Child Of the hand bone, inverse set on the grip frame
    scene.frame_set(T_GRIP)
    bpy.context.view_layer.update()
    Hb = np.array(ao.matrix_world @ ao.pose.bones['hand'].matrix)
    con = book.constraints.new('CHILD_OF')
    con.target = ao; con.subtarget = 'hand'
    con.inverse_matrix = Matrix(np.linalg.inv(Hb).tolist())
    prefs = bpy.context.preferences.edit
    prefs.keyframe_new_interpolation_type = 'CONSTANT'
    con.influence = 0.0; con.keyframe_insert('influence', frame=T_GRIP - 1)
    con.influence = 1.0; con.keyframe_insert('influence', frame=T_GRIP)
    # lift off the shelf, then slide out (carried by the hand)
    loc_G = Vector(ao.location)
    for f in range(T_GRIP + 1, end + 1):
        ao.location = loc_G + Vector(pull_offset(f))
        ao.keyframe_insert('location', frame=f)
    info = dict(mode=mode, end=end, grip=T_GRIP, grip_off=[round(float(v), 4) for v in grip_off])
    if mode == 'blue':
        def dy(f):
            return pull_offset(f)[1] if f > T_GRIP else 0.0   # y only (red sees blue leave)
        bpy.context.view_layer.update()
        cen_before = np.array(red.location)
        bpy.ops.object.select_all(action='DESELECT')
        red.select_set(True); bpy.context.view_layer.objects.active = red
        bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
        out, land = red_fall(red, BOOKS['Book3_Untold'], lambda f: dy(f), T_END_RED, T_GRIP)
        yaw = float(red.rotation_euler[2])
        key_red(red, out, float(red.location[1]), yaw)
        info.update(red_land=land)
        os.makedirs(CACHE, exist_ok=True)
        json.dump({'red_landing_frame': land}, open(os.path.join(CACHE, 'red_landing.json'), 'w'))
    scene.frame_set(T_GRIP)
    return info
