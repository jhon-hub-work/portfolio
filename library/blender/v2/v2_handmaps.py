"""HM5: painted detail map for the back of the hand (veins, extensor tendons, knuckle/finger-joint creases).
Rest-space plane (x thumb+, z fingers-, metres, same space as the hand mesh).  Channels:  R = veins   G = creases (dents)   B = tendon ridges + knuckle gather.
Sampled in the skin shader through the mesh 'Generated' coordinates, so it deforms with the hand.  Pure numpy.
"""
import math
import numpy as np

X0, X1 = -0.090, 0.120
Z0, Z1 = -0.280, 0.060
W, H = 1050, 1700            # 0.2 mm / px


def _catmull(pts, step=0.0015):
    pts = np.array(pts, float)
    P = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        n = max(2, int(np.linalg.norm(p2 - p1) / step))
        for t in np.linspace(0, 1, n, endpoint=False):
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(pts[-1])
    return np.array(out)


def _stroke(img, pts, s0, s1, amp=1.0, wob=0.0004, seed=0, soft=1.0):
    """gaussian-profile stroke along a catmull-rom path (x,z metres); sigma tapers s0 -> s1; max-combined into img."""
    rng = np.random.default_rng(seed)
    path = _catmull(pts)
    if wob:
        ph = rng.uniform(0, 6.28, 2)
        s = np.cumsum(np.r_[0, np.linalg.norm(np.diff(path, axis=0), axis=1)])
        nrm = np.gradient(path, axis=0); nrm = np.stack([-nrm[:, 1], nrm[:, 0]], 1); nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-9
        path = path + nrm * (wob * (np.sin(s * 160 + ph[0]) * 0.6 + np.sin(s * 330 + ph[1]) * 0.4))[:, None]
    n = len(path)
    px = lambda x: (x - X0) / (X1 - X0) * W
    pz = lambda z: (z - Z0) / (Z1 - Z0) * H
    for i in range(n - 1):
        a, b = path[i], path[i + 1]
        t = i / max(1, n - 2)
        sg = s0 + (s1 - s0) * t
        mod = amp * (0.85 + 0.15 * math.sin(t * 9 + seed))
        pad = 3.5 * sg
        xa, xb = min(a[0], b[0]) - pad, max(a[0], b[0]) + pad
        za, zb = min(a[1], b[1]) - pad, max(a[1], b[1]) + pad
        ia, ib = int(max(0, px(xa))), int(min(W, px(xb) + 1))
        ja, jb = int(max(0, pz(za))), int(min(H, pz(zb) + 1))
        if ia >= ib or ja >= jb:
            continue
        gx = X0 + (np.arange(ia, ib) + 0.5) / W * (X1 - X0)
        gz = Z0 + (np.arange(ja, jb) + 0.5) / H * (Z1 - Z0)
        GX, GZ = np.meshgrid(gx, gz)
        ab = b - a; L2 = ab @ ab + 1e-12
        tt = np.clip(((GX - a[0]) * ab[0] + (GZ - a[1]) * ab[1]) / L2, 0, 1)
        d2 = (GX - (a[0] + tt * ab[0])) ** 2 + (GZ - (a[1] + tt * ab[1])) ** 2
        v = mod * np.exp(-d2 / (2 * (sg * soft) ** 2))
        sl = img[ja:jb, ia:ib]
        np.maximum(sl, v.astype(np.float32), out=sl)


def make(F):
    """F = b_hand.FINGERS after reshape: name -> (xc, xw, zMCP, zPIP, zDIP, zTIP).  Returns float32 (H, W, 3), row 0 = Z0."""
    veins = np.zeros((H, W), np.float32); creases = np.zeros((H, W), np.float32); tend = np.zeros((H, W), np.float32)
    zm = float(np.mean([F[k][2] for k in F]))
    xs = {k: F[k][0] for k in F}
    gap = {'im': (xs['index'] + xs['middle']) / 2, 'mr': (xs['middle'] + xs['ring']) / 2, 'rp': (xs['ring'] + xs['pinky']) / 2}
    # dorsal venous network: arch proximal to the knuckles, three metacarpal veins into it, two main trunks to the wrist
    arch = [(xs['pinky'] + 0.004, zm + 0.020), (gap['rp'], zm + 0.034), (gap['mr'], zm + 0.040), (gap['im'], zm + 0.038), (xs['index'] - 0.002, zm + 0.030)]
    _stroke(veins, arch, 0.0022, 0.0022, 0.40, wob=0.0012, seed=1)
    for k, (g, dz) in enumerate(((gap['im'], 0.030), (gap['mr'], 0.036), (gap['rp'], 0.030))):
        _stroke(veins, [(g, zm - 0.004), (g + 0.001, zm + 0.012), (g, zm + dz)], 0.0013, 0.0017, 0.65, wob=0.0010, seed=2 + k)
    _stroke(veins, [(xs['index'] - 0.002, zm + 0.030), (xs['index'] - 0.006, zm + 0.060), (xs['index'] - 0.010, zm + 0.092), (xs['index'] - 0.012, zm + 0.130)], 0.0024, 0.0030, 1.0, wob=0.0012, seed=7)
    _stroke(veins, [(xs['pinky'] + 0.004, zm + 0.020), (xs['pinky'] + 0.002, zm + 0.060), (xs['pinky'] + 0.004, zm + 0.100), (xs['pinky'] + 0.008, zm + 0.135)], 0.0021, 0.0027, 0.85, wob=0.0012, seed=8)
    _stroke(veins, [(gap['mr'], zm + 0.040), (gap['mr'] + 0.002, zm + 0.075), (gap['mr'] + 0.001, zm + 0.115)], 0.0016, 0.0021, 0.65, wob=0.0010, seed=9)
    # extensor tendons: faint ridges from each knuckle toward the wrist
    for k, (nm, (xc, xw, zmcp, zp, zd, zt)) in enumerate(F.items()):
        _stroke(tend, [(xc, zmcp + 0.004), (xc * 0.9 + 0.003, zmcp + 0.040), (xc * 0.75 + 0.005, zmcp + 0.095)], 0.0030, 0.0034, 0.40, wob=0.0003, seed=20 + k)
        # knuckle head gather: soft blob at the MCP
        gx = X0 + (np.arange(W) + 0.5) / W * (X1 - X0); gz = Z0 + (np.arange(H) + 0.5) / H * (Z1 - Z0)
        GX, GZ = np.meshgrid(gx, gz)
        blob = 0.65 * np.exp(-(((GX - xc) / (xw * 1.3)) ** 2 + ((GZ - (zmcp + 0.002)) / 0.007) ** 2))
        np.maximum(tend, blob.astype(np.float32), out=tend)
    # creases across the finger joints (dorsal): 3 fine lines at the PIP, 2 at the DIP, short arcs at the knuckle
    for k, (nm, (xc, xw, zmcp, zp, zd, zt)) in enumerate(F.items()):
        hw = xw * 0.85
        for j, off in enumerate((-0.0032, 0.0, 0.0032)):
            _stroke(creases, [(xc - hw, zp + off - 0.0005), (xc, zp + off + 0.0008), (xc + hw, zp + off - 0.0004)], 0.00055, 0.00055, 0.95 - 0.2 * abs(j - 1), wob=0.0002, seed=40 + 3 * k + j)
        for j, off in enumerate((-0.0022, 0.0022)):
            _stroke(creases, [(xc - hw * 0.8, zd + off), (xc, zd + off + 0.0006), (xc + hw * 0.8, zd + off)], 0.0005, 0.0005, 0.8, wob=0.0002, seed=60 + 2 * k + j)
        for j, off in enumerate((-0.0075, 0.0075)):
            _stroke(creases, [(xc - hw * 0.7, zmcp + 0.002 + off), (xc, zmcp + 0.002 + off * 0.7), (xc + hw * 0.7, zmcp + 0.002 + off)], 0.0007, 0.0007, 0.75, wob=0.0002, seed=80 + 2 * k + j)
    return np.stack([veins, creases, tend], -1)


if __name__ == '__main__':
    import sys, cv2
    F = {'pinky': (-0.04465, 0.0108, -0.1104, -0.15576, -0.18348, -0.21648), 'ring': (-0.01235, 0.0099, -0.1104, -0.17028, -0.20592, -0.24684),
         'middle': (0.01615, 0.0099, -0.108, -0.17688, -0.21648, -0.26136), 'index': (0.0494, 0.0099, -0.1116, -0.17292, -0.2112, -0.24948)}
    m = make(F)
    cv2.imwrite(sys.argv[1], (np.clip(m[::-1, :, ::-1], 0, 1) * 255).astype(np.uint8))
