"""2D fit of the rigged hand + sleeve (numpy forward kinematics, linear-blend skinning) to the GIF through the fitted V2 camera.

  model = Model();  P = default pose;  verts = model.skin(P)->(N,3) world;  px = model.project(verts)
Silhouette chamfer (both ways) on the skin and the sleeve + tip landmarks + soft human-limit priors.  Pure numpy/scipy/cv2.
Run (sci venv):  fit2.py <frame> [--starts N]  -> hand_track/fit_<frame>.json
"""
import sys, os, math, json, time
import numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); V2 = os.path.dirname(HERE)
sys.path.insert(0, V2)
import v2_cfg as C
from scipy.optimize import least_squares

# ------------------------------------------------------------------ camera (GIF 640x360, the fitted V2 camera)
TH = math.radians(C.CAM['theta'])
CAM_C = np.array(C.CAM['loc'])
CAM_A = np.array([-math.cos(TH), math.sin(TH), 0.0])        # forward
CAM_R = np.array([math.sin(TH), math.cos(TH), 0.0])         # right
CAM_U = np.array([0.0, 0.0, 1.0])
FPX = C.CAM['lens'] / 36.0 * 640.0
V0 = 180.0 + C.CAM['shift_y'] * 640.0
U0 = 320.0
W_, H_ = 640, 360
SS = 2                                                      # mask supersampling


def project(X):
    d = X - CAM_C
    z = d @ CAM_A
    return np.stack([U0 + FPX * (d @ CAM_R) / z, V0 - FPX * (d @ CAM_U) / z], -1)


def unproject_depth(uv, z):
    """world point at camera-axis depth z through pixel uv"""
    x = (uv[0] - U0) / FPX * z
    y = -(uv[1] - V0) / FPX * z
    return CAM_C + CAM_A * z + CAM_R * x + CAM_U * y


def rotx(a):
    c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def roty(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rotz(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


NAMES = ['tx', 'ty', 'tz', 'elev', 'azim', 'roll', 's', 'hx', 'hy', 'hz',
         'i1x', 'i1z', 'i2', 'i3', 'm1', 'm2', 'm3', 'r1', 'r2', 'r3', 'p1', 'p2', 'p3', 't1x', 't1z', 't2', 't3', 'm1z', 'r1z', 'p1z', 'kc', 'kb0', 'kb1', 'sx', 'sy', 'sz']
BONE_OF = {'m1z': ('middle.01', 2), 'r1z': ('ring.01', 2), 'p1z': ('pinky.01', 2), 'i1x': ('index.01', 0), 'i1z': ('index.01', 2), 'i2': ('index.02', 0), 'i3': ('index.03', 0),
           'm1': ('middle.01', 0), 'm2': ('middle.02', 0), 'm3': ('middle.03', 0),
           'r1': ('ring.01', 0), 'r2': ('ring.02', 0), 'r3': ('ring.03', 0),
           'p1': ('pinky.01', 0), 'p2': ('pinky.02', 0), 'p3': ('pinky.03', 0),
           't1x': ('thumb.01', 0), 't1z': ('thumb.01', 2), 't2': ('thumb.02', 0), 't3': ('thumb.03', 0),
           'hx': ('hand', 0), 'hy': ('hand', 1), 'hz': ('hand', 2)}
LIM = {'m1z': (-14, 14), 'r1z': (-14, 14), 'p1z': (-22, 14), 'sz': (0.9, 1.8), 'sx': (0.9, 1.6), 'sy': (0.9, 1.8), 'kc': (0.6, 1.8), 'kb0': (0.6, 1.8), 'kb1': (0.6, 1.8), 'elev': (-80, 80), 's': (0.6, 1.6), 'hx': (-60, 55), 'hy': (-25, 25), 'hz': (-40, 40),
       'i1x': (-15, 85), 'i1z': (-18, 18), 'i2': (0, 105), 'i3': (0, 80), 'm1': (-15, 90), 'm2': (0, 105), 'm3': (0, 80),
       'r1': (-15, 90), 'r2': (0, 105), 'r3': (0, 80), 'p1': (-15, 90), 'p2': (0, 105), 'p3': (0, 80),
       't1x': (-20, 70), 't1z': (-45, 35), 't2': (-15, 60), 't3': (-15, 60)}
S_PRIOR = float(os.environ.get('S_PRIOR', 1.1)); S_W = float(os.environ.get('S_W', 4)); SPINE_Y = float(os.environ.get('SPINE_Y', 0.012)); SPINE_W = float(os.environ.get('SPINE_W', 300))
STEP = {'sz': 0.04, 'sx': 0.04, 'sy': 0.04, 'kc': 0.04, 'kb0': 0.04, 'kb1': 0.04, 'tx': 0.004, 'ty': 0.004, 'tz': 0.004, 'elev': 2.5, 'azim': 2.5, 'roll': 3.0, 's': 0.02}


class Model:
    def __init__(self, path=os.path.join(HERE, 'model.npz'), mirror=False):
        d = np.load(path, allow_pickle=True)
        self.V, self.T, self.W = d['V'].copy(), d['T'], d['W']
        self.rest, self.parent = d['rest'], d['parent']
        self.names = [str(n) for n in d['names']]
        self.SV, self.ST = d['SV'], d['ST']
        self.bidx = {n: i for i, n in enumerate(self.names)}
        self.mirror = mirror
        # left hand = the right-hand rig mirrored in space AFTER skinning (same as an X=-1 armature object in Blender)
        self.flip = np.array([-1.0, 1.0, 1.0]) if mirror else np.ones(3)
        self.irest = np.linalg.inv(self.rest)
        # coarse sleeve grid for the silhouette (SV is rows x nu, row-major)
        nu = 192
        nrow = len(self.SV) // nu
        rows = list(range(0, nrow - 1, 4)) + [nrow - 1]
        cols = list(range(0, nu, 6))
        tri = []
        for a, b in zip(rows[:-1], rows[1:]):
            for ci, c in enumerate(cols):
                c2 = cols[(ci + 1) % len(cols)]
                q = (a * nu + c, a * nu + c2, b * nu + c2, b * nu + c)
                tri.append((q[0], q[1], q[2])); tri.append((q[0], q[2], q[3]))
        self.ST = np.array(tri)
        # skin triangles used for the silhouette: hand + the sliver of wrist that the cuff does not cover
        cz = self.V[self.T, 2].mean(1)
        self.Tm = self.T[cz < 0.034]
        self.hand_vis = np.where(self.V[:, 2] < 0.030)[0]
        # fingertips: lowest vertices of every finger column, thumb: farthest along its bone
        V = self.V
        sgn = 1.0
        cols = {'index': 0.052, 'middle': 0.017, 'ring': -0.013, 'pinky': -0.047}
        self.tipv = {}
        for nm, xc in cols.items():
            xc *= sgn
            m = np.where(np.abs(V[:, 0] - xc) < 0.014)[0]
            m = m[V[m, 2] < -0.05]
            j = m[np.argmin(V[m, 2])]
            self.tipv[nm] = j
        b3 = self.bidx['thumb.03']
        h, t = d['heads'][b3].copy(), d['tails'][b3].copy()
        dirv = (t - h) / np.linalg.norm(t - h)
        sel = np.where((V[:, 2] < -0.04) & (np.sign(V[:, 0]) == sgn) & (np.abs(V[:, 0]) > 0.06))[0]
        self.tipv['thumb'] = sel[np.argmax((V[sel] - h) @ dirv)]
        self.tip_idx = np.array([self.tipv[k] for k in ('thumb', 'index', 'middle', 'ring', 'pinky')])
        self.tip_names = ['thumb', 'index', 'middle', 'ring', 'pinky']

    # ---------------------------------------------------------------- pose -> matrices
    def world(self, p):
        e = np.array([math.cos(math.radians(p['elev'])) * math.cos(math.radians(p['azim'])),
                      math.cos(math.radians(p['elev'])) * math.sin(math.radians(p['azim'])),
                      math.sin(math.radians(p['elev']))])
        xc = np.cross([0, 0, 1.0], e); xc /= np.linalg.norm(xc)
        yc = np.cross(e, xc)
        R = np.stack([xc, yc, e], 1) @ rotz(math.radians(p['roll']))
        Mw = np.eye(4); Mw[:3, :3] = R * p['s']; Mw[:3, 3] = [p['tx'], p['ty'], p['tz']]
        return Mw

    def scaled_rest(self, p):
        sx, sy, sz = p.get('sx', 1.0), p.get('sy', 1.0), p.get('sz', 1.0)
        if sx == 1.0 and sy == 1.0 and sz == 1.0:
            return self.rest, self.irest
        r = self.rest.copy(); r[:, 0, 3] *= sx; r[:, 1, 3] *= sy; r[:, 2, 3] *= sz
        return r, np.linalg.inv(r)

    def pose_mats(self, p):
        rest, irest = self.scaled_rest(p)
        loc = {}
        for k, (b, ax) in BONE_OF.items():
            e = loc.setdefault(b, [0.0, 0.0, 0.0])
            e[ax] = math.radians(p.get(k, 0.0))
        B = len(self.names)
        P = np.zeros((B, 4, 4))
        for i in range(B):
            e = loc.get(self.names[i], [0, 0, 0])
            R = np.eye(4); R[:3, :3] = rotz(e[2]) @ roty(e[1]) @ rotx(e[0])
            par = self.parent[i]
            if par < 0:
                P[i] = rest[i] @ R
            else:
                P[i] = P[par] @ irest[par] @ rest[i] @ R
        return P

    def skin(self, p, Mw=None):
        Mw = self.world(p) if Mw is None else Mw
        P = self.pose_mats(p)
        S = np.einsum('bij,bjk->bik', P, self.scaled_rest(p)[1])        # (B,4,4) rest->posed (armature space)
        Vh = np.concatenate([self.V * np.array([p.get('sx', 1.0), p.get('sy', 1.0), p.get('sz', 1.0)]), np.ones((len(self.V), 1))], 1)
        out = np.einsum('vb,bij,vj->vi', self.W, S, Vh)
        return ((out[:, :3] * self.flip) @ Mw[:3, :3].T) + Mw[:3, 3]

    def sleeve(self, p):
        Mw = self.world(p)
        SV = self.SV.copy()
        z = SV[:, 2]
        kc, kb0, kb1 = p.get('kc', 1.0), p.get('kb0', 1.0), p.get('kb1', 1.0)
        t = np.clip((z - 0.075) / 0.545, 0, 1)
        k = np.where(z <= 0.075, kc, kb0 + (kb1 - kb0) * t)
        SV[:, 0] *= k; SV[:, 1] *= k
        return ((SV * self.flip) @ Mw[:3, :3].T) + Mw[:3, 3]


def raster(px, tris, ss=SS):
    m = np.zeros((H_ * ss, W_ * ss), np.uint8)
    q = np.round(np.clip(np.nan_to_num(px, nan=-1e4, posinf=1e4, neginf=-1e4), -2000, 3000) * ss * 16).astype(np.int32)         # 4 bit subpixel
    for t in tris:
        cv2.fillConvexPoly(m, q[t], 255, lineType=cv2.LINE_8, shift=4)      # NB: fillPoly of many polygons is even-odd -> overlaps cancel
    return m


def boundary(m):
    return (m > 0) & ~(cv2.erode(m, np.ones((3, 3), np.uint8)) > 0)


def dt_to(mask_bool):
    """distance (px at SS scale) from every pixel to the nearest True pixel of mask_bool"""
    return cv2.distanceTransform((~mask_bool).astype(np.uint8), cv2.DIST_L2, 3)


class RefFrame:
    def __init__(self, skin, sleeve_poly, tips, ss=SS):
        """skin: uint8 mask 360x640 (255 inside) ; sleeve_poly: list of (x,y) ; tips: list of (x,y) unlabeled visible fingertips"""
        self.ss = ss
        self.skin = cv2.resize(skin, (W_ * ss, H_ * ss), interpolation=cv2.INTER_NEAREST)
        sl = np.zeros((H_ * ss, W_ * ss), np.uint8)
        cv2.fillPoly(sl, [np.round(np.array(sleeve_poly) * ss).astype(np.int32)], 255)
        self.sleeve = sl
        self.tips = np.array(list(tips.values()) if isinstance(tips, dict) else tips, float).reshape(-1, 2)
        self.tip_labels = list(tips.keys()) if isinstance(tips, dict) else None
        self.pre = {}
        for nm, m in (('skin', self.skin), ('sleeve', self.sleeve)):
            b = boundary(m)
            # ignore the frame border
            bw = 6 * ss
            b[:bw, :] = False; b[-bw:, :] = False; b[:, :bw] = False; b[:, -bw:] = False
            ys, xs = np.nonzero(b)
            sel = np.arange(0, len(xs), max(1, len(xs) // 160))
            self.pre[nm] = dict(dt=dt_to(b), pts=np.stack([xs[sel], ys[sel]], 1))
        self.out_skin = cv2.distanceTransform((self.skin == 0).astype(np.uint8), cv2.DIST_L2, 3) / ss      # px outside the skin mask (0 inside)


def chamfer(modmask, ref, name):
    ss = ref.ss
    b = boundary(modmask)
    bw = 6 * ss
    b[:bw, :] = False; b[-bw:, :] = False; b[:, :bw] = False; b[:, -bw:] = False
    pre = ref.pre[name]
    # reference boundary pts -> model boundary
    if b.any():
        dtm = dt_to(b)
        r1 = dtm[pre['pts'][:, 1], pre['pts'][:, 0]] / ss
        ys, xs = np.nonzero(b)
        sel = np.linspace(0, len(xs) - 1, 160).astype(int)
        r2 = pre['dt'][ys[sel], xs[sel]] / ss
    else:
        r1 = np.full(len(pre['pts']), 60.0); r2 = np.full(160, 60.0)
    return r1, r2


class Fitter:
    def __init__(self, model, ref, weights=None):
        self.m, self.ref = model, ref
        self.w = dict(skin=1.0, sleeve=1.0, tips=1.5, prior=1.0, inside=1.5)
        if weights:
            self.w.update(weights)
        self.free = list(NAMES); self.fixed = {}

    def pdict(self, vec):
        return dict(zip(self.free, vec), **{k: v for k, v in self.fixed.items() if k not in self.free})

    def residual(self, vec):
        p = self.pdict(vec)
        X = self.m.skin(p)
        px = project(X)
        res = []
        sk = raster(px, self.m.Tm)
        r1, r2 = chamfer(sk, self.ref, 'skin')
        res += [self.w['skin'] * r1 / math.sqrt(len(r1) / 40), self.w['skin'] * r2 / math.sqrt(len(r2) / 40)]
        sl = raster(project(self.m.sleeve(p)), self.m.ST)
        s1, s2 = chamfer(sl, self.ref, 'sleeve')
        res += [self.w['sleeve'] * s1 / math.sqrt(len(s1) / 40), self.w['sleeve'] * s2 / math.sqrt(len(s2) / 40)]
        # containment: every hand vertex should lie inside the reference skin mask
        vi = self.m.hand_vis
        q = np.clip(np.round(px[vi] * self.ref.ss).astype(int), [0, 0], [W_ * self.ref.ss - 1, H_ * self.ref.ss - 1])
        res.append(self.w['inside'] * np.maximum(self.ref.out_skin[q[:, 1], q[:, 0]] - 1.5, 0) / math.sqrt(len(vi) / 40))
        tp = px[self.m.tip_idx]
        if len(self.ref.tips):
            if self.ref.tip_labels:
                ids = [self.m.tip_names.index(n) for n in self.ref.tip_labels]
                d = np.linalg.norm(self.ref.tips - tp[ids], axis=1)
            else:
                d = np.linalg.norm(self.ref.tips[:, None, :] - tp[None], axis=2).min(1)
            res.append(self.w['tips'] * d)
        pr = []
        for k in self.free:
            if k in LIM:
                lo, hi = LIM[k]; v = p[k]
                pr.append(max(0, lo - v) * 0.5 + max(0, v - hi) * 0.5)
        pr.append((p['s'] - S_PRIOR) * S_W)
        # fingertips must stay in front of the book spines (spine apex plane y = 0.012) when they are over the shelf
        ty = X[self.m.tip_idx, 1]
        pr.extend(list(np.maximum(0, ty - SPINE_Y) * SPINE_W))
        res.append(self.w['prior'] * np.array(pr))
        return np.concatenate(res)

    def jac(self, vec):
        f0 = self.residual(vec)
        J = np.zeros((len(f0), len(vec)))
        for i, k in enumerate(self.free):
            h = STEP.get(k, 3.0)
            v = vec.copy(); v[i] += h
            J[:, i] = (self.residual(v) - f0) / h
        return J

    def run(self, p0, free=None, fixed=None, iters=60):
        self.free = list(free or NAMES)
        self.fixed = dict(p0)
        vec = np.array([p0[k] for k in self.free], float)
        lo = np.array([LIM.get(k, (-1e9, 1e9))[0] for k in self.free]); hi = np.array([LIM.get(k, (-1e9, 1e9))[1] for k in self.free])
        vec = np.clip(vec, lo, hi)
        sol = least_squares(self.residual, vec, jac=self.jac, bounds=(lo, hi), max_nfev=iters, x_scale=np.array([STEP.get(k, 3.0) for k in self.free]) * 4, loss='soft_l1', f_scale=3.0)
        out = dict(p0); out.update(dict(zip(self.free, sol.x)))
        return out, sol.cost


def default_pose(wrist_uv, depth, elbow_dir_world=None):
    t = unproject_depth(wrist_uv, depth)
    e = np.array([-0.55, -0.55, -0.25]) if elbow_dir_world is None else np.array(elbow_dir_world)
    e = e / np.linalg.norm(e)
    p = dict(tx=t[0], ty=t[1], tz=t[2], elev=math.degrees(math.asin(e[2])), azim=math.degrees(math.atan2(e[1], e[0])), roll=0.0, s=1.05,
             hx=-10, hy=0, hz=0, i1x=15, i1z=0, i2=25, i3=20, m1=30, m2=40, m3=25, r1=40, r2=50, r3=30, p1=45, p2=55, p3=30,
             t1x=10, t1z=-10, t2=10, t3=10, kc=1.0, kb0=1.0, kb1=1.0, sx=1.0, sy=1.0, sz=1.0, m1z=0.0, r1z=0.0, p1z=0.0)
    return p


def overlay(model, p, bgr, ref=None):
    im = bgr.copy()
    px = project(model.skin(p))
    sk = raster(px, model.Tm, 1)
    sl = raster(project(model.sleeve(p)), model.ST, 1)
    for m, col in ((sl, (255, 128, 0)), (sk, (0, 255, 0))):
        cnt, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        cv2.drawContours(im, cnt, -1, col, 1)
    if ref is not None:
        for m, col in ((ref.sleeve, (0, 128, 255)), (ref.skin, (0, 0, 255))):
            m1 = cv2.resize(m, (W_, H_), interpolation=cv2.INTER_NEAREST)
            cnt, _ = cv2.findContours(m1, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(im, cnt, -1, col, 1)
        for x, y in ref.tips:
            cv2.circle(im, (int(x), int(y)), 3, (255, 0, 255), -1)
    for i, t in zip(model.tip_idx, model.tip_names):
        x, y = px[i]
        cv2.circle(im, (int(x), int(y)), 2, (0, 255, 255), -1)
        cv2.putText(im, t[:2], (int(x) + 3, int(y)), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (0, 255, 255), 1)
    return im
