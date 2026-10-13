"""hm5_manual.py <frame> k=v ... : override finger params of fit_<fr>_L_hm5.json (or fit_<fr>_L.json with 'base') and report silhouette metrics; writes fit_<fr>_L_hm5.json"""
import sys, os, json, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit2 as F, refdata as R
HERE = os.path.dirname(os.path.abspath(__file__))
fr = int(sys.argv[1]); args = sys.argv[2:]
base = 'fit_%02d_L.json' % fr if 'base' in args else 'fit_%02d_L_hm5.json' % fr
d = json.load(open(os.path.join(HERE, base))); p = d['p']
for a in args:
    if '=' in a:
        k, v = a.split('='); p[k] = float(v)
m = F.Model(mirror=True); ref = F.RefFrame(R.skin(fr), R.SLEEVE[fr], R.TIPS[fr])
px = F.project(m.skin(p)); tp = px[m.tip_idx]
sk = F.raster(px, m.Tm); a_ = sk > 0; b_ = ref.skin > 0
r1, r2 = F.chamfer(sk, ref, 'skin')
print('IoU', round(float((a_ & b_).sum() / max(1, (a_ | b_).sum())), 3), 'chamfer', round(float(r1.mean()), 1), round(float(r2.mean()), 1), 'tips(th,in,mi,ri,pi)', np.round(tp).astype(int).tolist())
d['p'] = p; json.dump(d, open(os.path.join(HERE, 'fit_%02d_L_hm5.json' % fr), 'w'), indent=1)
img = cv2.imread(os.path.join(HERE, '..', 'ref_frames', 'f%02d.png' % fr))
cv2.imwrite(os.path.join(HERE, 'fit_%02d_L_hm5.png' % fr), F.overlay(m, p, img, ref))
