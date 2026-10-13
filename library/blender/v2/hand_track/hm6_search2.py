"""hm6_search2.py <frame> <finger i|m|r|p> mcpmax pipmax dipmax : grid incl. abduction z"""
import sys, os, json, itertools, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit2 as F
HERE = os.path.dirname(os.path.abspath(__file__))
fr = int(sys.argv[1]); fc = sys.argv[2]; mm, pm, dm = [float(v) for v in sys.argv[3:6]]
p0 = json.load(open(os.path.join(HERE, 'fit_%02d_L_hm5.json' % fr)))['p']
m = F.Model(mirror=True)
fname = {'i': 'index', 'm': 'middle', 'r': 'ring', 'p': 'pinky'}[fc]
bi = [m.bidx['%s.%02d' % (fname, k)] for k in (1, 2, 3)]
G = np.where(m.W[:, bi].sum(1) > 0.5)[0]
K = {'i': ('i1x', 'i2', 'i3', 'i1z'), 'm': ('m1', 'm2', 'm3', 'm1z'), 'r': ('r1', 'r2', 'r3', 'r1z'), 'p': ('p1', 'p2', 'p3', 'p1z')}[fc]
face = lambda x: np.where((x > -0.082) & (x < 0.029), 0.0225, 0.0100) - 0.002
ti = ['thumb', 'index', 'middle', 'ring', 'pinky'].index(fname)
rows = []
for a, b, c, z in itertools.product(range(int(os.environ.get("MCP0", 30)), int(mm) + 1, 5), range(8, int(pm) + 1, 4), range(4, int(dm) + 1, 4), range(-12, 15, 4)):
    p = dict(p0); p[K[0]], p[K[1]], p[K[2]], p[K[3]] = a, b, c, z
    X = m.skin(p); V = X[G]
    inz = (V[:, 0] > -0.21) & (V[:, 0] < 0.10) & (V[:, 2] > -0.01) & (V[:, 2] < 0.31)
    pen = (V[inz, 1] - face(V[inz, 0])).max() * 1000 if inz.any() else -99
    t = F.project(X[m.tip_idx[ti]][None])[0]
    rows.append((a, b, c, z, pen, t))
ok = [r for r in rows if r[4] <= 0]
ok.sort(key=lambda r: abs(r[1]-28)+abs(r[2]-14)+0.5*r[0])
print(fname, 'feasible', len(ok), '/', len(rows), 'current', [round(p0[k], 1) for k in K])
for r in ok[:14]:
    print('  MCP %d PIP %d DIP %d z %d pen %.1f tip (%d,%d)' % (r[0], r[1], r[2], r[3], r[4], r[5][0], r[5][1]))
