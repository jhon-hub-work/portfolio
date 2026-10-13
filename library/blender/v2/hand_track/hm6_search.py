"""hm6_search.py <frame> [limit_mm]: per finger grid over (MCP,PIP,DIP): feasible = no hand vertex of that finger deeper than the spine face (planes from the book bboxes) ; list the straightest ones + tip pixels"""
import sys, os, json, itertools, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit2 as F
HERE = os.path.dirname(os.path.abspath(__file__))
fr = int(sys.argv[1]); margin = float(sys.argv[2]) / 1000 if len(sys.argv) > 2 else 0.002
p0 = json.load(open(os.path.join(HERE, sys.argv[3] if len(sys.argv) > 3 else 'fit_%02d_L_hm5.json' % fr)))['p']
m = F.Model(mirror=True)
names = list(m.names)
grp = {}
for f in ('index', 'middle', 'ring', 'pinky'):
    bi = [m.bidx['%s.%02d' % (f, k)] for k in (1, 2, 3)]
    wf = m.W[:, bi].sum(1)
    grp[f] = np.where((wf > 0.5))[0]
KEY = {'index': ('i1x', 'i2', 'i3'), 'middle': ('m1', 'm2', 'm3'), 'ring': ('r1', 'r2', 'r3'), 'pinky': ('p1', 'p2', 'p3')}
def face(x):
    return np.where((x > -0.082) & (x < 0.029), 0.0225, 0.0100) - margin
res = {}
for f, (k1, k2, k3) in KEY.items():
    rows = []
    for a, b, c in itertools.product(range(10, 85, 5), range(8, 40, 4), range(4, 24, 4)):
        p = dict(p0); p[k1], p[k2], p[k3] = a, b, c
        X = m.skin(p)
        V = X[grp[f]]
        inz = (V[:, 0] > -0.21) & (V[:, 0] < 0.10) & (V[:, 2] > -0.01) & (V[:, 2] < 0.31)
        pen = (V[inz, 1] - face(V[inz, 0])).max() if inz.any() else -1
        tip = F.project(X[m.tip_idx[['thumb', 'index', 'middle', 'ring', 'pinky'].index(f)]][None])[0]
        rows.append((a, b, c, pen * 1000, tip))
    ok = [r for r in rows if r[3] <= 0]
    ok.sort(key=lambda r: r[0] + r[1] + r[2])
    print(f, 'feasible', len(ok), 'of', len(rows), '; current', [p0[k] for k in (k1, k2, k3)])
    for r in ok[:6]:
        print('   MCP %2d PIP %2d DIP %2d  pen %.1f mm  tip px (%d,%d)' % (r[0], r[1], r[2], r[3], r[4][0], r[4][1]))
