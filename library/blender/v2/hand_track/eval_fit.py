"""eval_fit.py <frame> [L] : landmark / silhouette errors (px at 640x360) of fit_<frame>[_L].json"""
import sys, json, numpy as np, cv2
sys.path.insert(0, '.')
import fit2 as F, refdata as R
fr = int(sys.argv[1]); L = 'L' in sys.argv[2:]
d = json.load(open('fit_%02d%s.json' % (fr, '_L' if L else ''))); p = d['p']
m = F.Model(mirror=L); ref = F.RefFrame(R.skin(fr), R.SLEEVE[fr], R.TIPS[fr])
X = m.skin(p); px = F.project(X)
out = {}
# fingertips
tp = px[m.tip_idx]
if ref.tip_labels:
    ids = [m.tip_names.index(n) for n in ref.tip_labels]
    e = np.linalg.norm(ref.tips - tp[ids], axis=1)
elif len(ref.tips):
    e = np.linalg.norm(ref.tips[:, None, :] - tp[None], axis=2).min(1)
else:
    e = np.array([])
out['tip_err'] = e.round(1).tolist()
# wrist centre (cuff end ring centre = (0,0,0.03) in rest)
WR = {14: (219, 238), 28: (241.5, 186.5)}
Mw = m.world(p)
wc = F.project((Mw[:3, :3] @ np.array([0, 0, 0.03]) + Mw[:3, 3])[None])[0]
if fr in WR: out['wrist_err'] = round(float(np.linalg.norm(wc - np.array(WR[fr]))), 1)
sk = F.raster(px, m.Tm); r1, r2 = F.chamfer(sk, ref, 'skin')
sl = F.raster(F.project(m.sleeve(p)), m.ST); s1, s2 = F.chamfer(sl, ref, 'sleeve')
out['skin_chamfer_ref2model'] = (round(float(r1.mean()), 1), round(float(r1.max()), 1))
out['skin_chamfer_model2ref'] = (round(float(r2.mean()), 1), round(float(r2.max()), 1))
out['sleeve_chamfer_ref2model'] = (round(float(s1.mean()), 1), round(float(s1.max()), 1))
out['sleeve_chamfer_model2ref'] = (round(float(s2.mean()), 1), round(float(s2.max()), 1))
a = (sk > 0); b = (ref.skin > 0)
out['skin_IoU'] = round(float((a & b).sum() / max(1, (a | b).sum())), 3)
a = (sl > 0); b = (ref.sleeve > 0)
out['sleeve_IoU'] = round(float((a & b).sum() / max(1, (a | b).sum())), 3)
out['s'] = round(p['s'], 3); out['wrist_world'] = [round(p[k], 3) for k in ('tx', 'ty', 'tz')]
print(fr, 'L' if L else 'R', json.dumps(out))
