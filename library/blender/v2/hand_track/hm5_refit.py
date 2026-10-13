"""HM5: re-fit the finger joints of fit_<fr>_L.json with 'relaxed hand' priors (no claw):
   * fingers close together: neighbouring abduction angles within a few degrees, pinky at most a little outward
   * gentle even curl: DIP <= ~28, PIP <= ~50, neighbouring joints within ~12-15 deg (index may be straighter)
 Arm / wrist / scale / sleeve parameters stay fixed (hand keeps its position + scale).  Silhouette + tip terms are the original ones.
 usage: hm5_refit.py <frame> [wspread wcurl] -> fit_<frame>_L_hm5.json + overlay png + metrics"""
import sys, os, json, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit2 as F, refdata as R
HERE = os.path.dirname(os.path.abspath(__file__))
fr = int(sys.argv[1])
WS = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
WC = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
DIPMAX = float(os.environ.get('DIPMAX', 28)); PIPMAX = float(os.environ.get('PIPMAX', 50)); MCPMAX = float(os.environ.get('MCPMAX', 50))


def hinge(v, lo, hi):
    return max(0.0, lo - v) + max(0.0, v - hi)


class Relaxed(F.Fitter):
    def residual(self, vec):
        r = super().residual(vec)
        p = self.pdict(vec)
        e = []
        # spread: index->middle ~parallel (+-3), middle->ring (+-3), pinky out at most 6 deg relative to ring
        e.append(WS * 0.9 * hinge(p['m1z'] - p['i1z'], 0, 5))        # middle at or toward the thumb side of the index... i.e. no fan between them
        e.append(WS * 0.9 * hinge(p['r1z'] - p['m1z'], -1, 3))
        e.append(WS * 0.9 * hinge(p['p1z'] - p['r1z'], -3, 3))
        # adduction toward the middle finger (rest mesh has ~1 cm gaps between the fingers): index - , ring + , pinky +
        e.append(WS * 0.9 * hinge(p['i1z'], -6, -1))
        e.append(WS * 0.9 * hinge(p['m1z'], -2, 3))
        e.append(WS * 0.9 * hinge(p['r1z'], 1, 6))
        e.append(WS * 0.9 * hinge(p['p1z'], 1, 8))
        # curl caps
        for k in ('i3', 'm3', 'r3', 'p3'):
            e.append(WC * 0.8 * hinge(p[k], 0, DIPMAX))
        for k in ('i2', 'm2', 'r2', 'p2'):
            e.append(WC * 0.6 * hinge(p[k], 0, PIPMAX))
        for k in ('i1x', 'm1', 'r1', 'p1'):
            e.append(WC * 0.5 * hinge(p[k], 0, MCPMAX))
        # evenness: neighbouring fingers curl alike (index may be straighter than its neighbour)
        for a_, b_, tol in (('m1', 'i1x', 16), ('r1', 'm1', 12), ('p1', 'r1', 12), ('m2', 'i2', 16), ('r2', 'm2', 12), ('p2', 'r2', 12), ('m3', 'i3', 12), ('r3', 'm3', 10), ('p3', 'r3', 10)):
            e.append(WC * 0.5 * hinge(p[a_] - p[b_], -tol, tol))
        # the pinky / ring DIP is never straighter than the PIP by a lot, middle DIP never hooks past PIP
        for pip, dip in (('i2', 'i3'), ('m2', 'm3'), ('r2', 'r3'), ('p2', 'p3')):
            e.append(WC * 0.5 * hinge(p[dip] - p[pip], -60, 4))
        return np.concatenate([r, np.array(e, float)])


p0 = json.load(open(os.path.join(HERE, 'fit_%02d_L.json' % fr)))['p']
m = F.Model(mirror=True)
ref = F.RefFrame(R.skin(fr), R.SLEEVE[fr], R.TIPS[fr])
FINGER = ['i1x', 'i1z', 'i2', 'i3', 'm1', 'm2', 'm3', 'r1', 'r2', 'r3', 'p1', 'p2', 'p3', 't1x', 't1z', 't2', 't3', 'm1z', 'r1z', 'p1z']
fit = Relaxed(m, ref)


def metrics(p):
    X = m.skin(p); px = F.project(X); tp = px[m.tip_idx]
    if ref.tip_labels:
        ids = [m.tip_names.index(n) for n in ref.tip_labels]; e = np.linalg.norm(ref.tips - tp[ids], axis=1)
    elif len(ref.tips):
        e = np.linalg.norm(ref.tips[:, None, :] - tp[None], axis=2).min(1)
    else:
        e = np.array([])
    sk = F.raster(px, m.Tm); a = sk > 0; b = ref.skin > 0
    r1, r2 = F.chamfer(sk, ref, 'skin')
    return dict(tip_err=e.round(1).tolist(), skin_IoU=round(float((a & b).sum() / max(1, (a | b).sum())), 3), chamfer=(round(float(r1.mean()), 1), round(float(r2.mean()), 1)))


def cost_of(pd):
    fit.free = list(FINGER); fit.fixed = dict(pd)
    r = fit.residual(np.array([pd[k] for k in FINGER]))
    f = 3.0
    return float(np.sum(2 * f * f * (np.sqrt(1 + (r / f) ** 2) - 1)))


def climb(pd, n=700, seed=0):
    """derivative-free stochastic hill climb on the finger joints (the raster cost is too noisy for finite-difference least squares)"""
    rng = np.random.default_rng(seed)
    cur = dict(pd); c = cost_of(cur)
    step = 6.0
    for it in range(n):
        if it and it % 175 == 0:
            step *= 0.55
        cand = dict(cur)
        for k in rng.choice(FINGER, size=rng.integers(1, 5), replace=False):
            lo, hi = F.LIM.get(k, (-90, 120))
            cand[k] = float(np.clip(cand[k] + rng.normal(0, step), lo, hi))
        cc = cost_of(cand)
        if cc < c:
            cur, c = cand, cc
    return cur, c


print('before', metrics(p0), 'cost', round(cost_of(p0), 1))
best = None
rng = np.random.default_rng(fr)
for trial in range(4):
    pp = dict(p0)
    if trial:
        for k in ('i2', 'm2', 'r2', 'p2'):
            pp[k] = float(np.clip(pp[k] * 0.7 + rng.uniform(0, 12), 0, 50))
        for k in ('i3', 'm3', 'r3', 'p3'):
            pp[k] = float(np.clip(pp[k] * 0.5 + rng.uniform(0, 8), 0, 28))
        for k in ('m1z', 'r1z', 'p1z', 'i1z'):
            pp[k] = float(pp[k] * 0.4)
    out, cost = climb(pp, 700, seed=trial)
    print('trial', trial, round(cost, 1), flush=True)
    if best is None or cost < best[1]:
        best = (out, cost)
out = best[0]
print('after ', metrics(out))
print({k: round(out[k], 1) for k in FINGER})
d = json.load(open(os.path.join(HERE, 'fit_%02d_L.json' % fr)))
d['p'] = out; d['note'] = 'HM5 relaxed-hand refit (fingers only, arm fixed)'
json.dump(d, open(os.path.join(HERE, 'fit_%02d_L_hm5.json' % fr), 'w'), indent=1)
img = cv2.imread(os.path.join(HERE, '..', 'ref_frames', 'f%02d.png' % fr))
cv2.imwrite(os.path.join(HERE, 'fit_%02d_L_hm5.png' % fr), F.overlay(m, out, img, ref))
