import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit2 as F
m = F.Model(mirror=True)
def joints(p):
    Mw = m.world(p); P = m.pose_mats(p); out = {}
    for f in ('index', 'middle', 'ring', 'pinky'):
        pts = []
        for s in ('01', '02', '03'):
            h = P[m.bidx['%s.%s' % (f, s)]][:3, 3]
            pts.append(((h * m.flip) @ Mw[:3, :3].T + Mw[:3, 3]) * 1000)
        out[f] = pts
    X = m.skin(p) * 1000
    for k, f in enumerate(('thumb', 'index', 'middle', 'ring', 'pinky')):
        out.setdefault(f, [])
        out[f].append(X[m.tip_idx[k]]) if f != 'thumb' else None
    return out
if __name__ == '__main__':
    fr = sys.argv[1]; src = sys.argv[2]
    p = json.load(open(src))['p']
    px = F.project(m.skin(p))
    for f, pts in joints(p).items():
        if f == 'thumb': continue
        print(f, ' | '.join('(%4d,%4d,%4d)' % tuple(np.round(q)) for q in pts))
