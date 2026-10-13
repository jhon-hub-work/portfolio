"""python run_fit.py <frame> [mirror]  : multi-start fit (stage 1 arm, stage 2 all) -> fit_<frame>[_L].json + fit_<frame>.png overlay"""
import sys, os, json, time, math, itertools
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit2 as F, refdata as R
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
fr = int(sys.argv[1]); mirror = 'L' in sys.argv[2:]
KFIX = None; SFIX = None
for a_ in sys.argv[2:]:
    if a_.startswith('sxy='):
        SFIX = [float(v) for v in a_[4:].split(',')]
    if a_.startswith('k='):
        KFIX = [float(v) for v in a_[2:].split(',')]
WRIST = {14: (219, 238), 28: (242, 190), 5: (60, 310)}
ARM = ['tx', 'ty', 'tz', 'elev', 'azim', 'roll', 's', 'hx', 'hy', 'hz', 'kc', 'kb0', 'kb1', 'sx', 'sy', 'sz']

def setup():
    m = F.Model(mirror=mirror)
    ref = F.RefFrame(R.skin(fr), R.SLEEVE[fr], R.TIPS[fr])
    return m, ref

def job(args):
    depth, azim, elev, roll, seed = args
    m, ref = setup()
    fit = F.Fitter(m, ref)
    p = F.default_pose(WRIST[fr], depth)
    p['azim'], p['elev'], p['roll'] = azim, elev, roll
    rng = np.random.default_rng(seed * 100 + int(roll))
    if seed:
        for k in ('i1x','i2','i3','m1','m2','m3','r1','r2','r3','p1','p2','p3'):
            p[k] = float(rng.uniform(5, 70))
        p['t1x'] = float(rng.uniform(-5, 40)); p['t1z'] = float(rng.uniform(-40, 15)); p['t2'] = float(rng.uniform(0, 40))
    arm, allp = list(ARM), list(F.NAMES)
    if KFIX:
        p['kc'], p['kb0'], p['kb1'] = KFIX
        arm = [k for k in arm if k not in ('kc', 'kb0', 'kb1')]; allp = [k for k in allp if k not in ('kc', 'kb0', 'kb1')]
    if SFIX:
        p['sx'], p['sy'], p['sz'] = SFIX
        arm = [k for k in arm if k not in ('sx', 'sy', 'sz')]; allp = [k for k in allp if k not in ('sx', 'sy', 'sz')]
    p1, c1 = fit.run(p, free=arm, iters=40)
    p2, c2 = fit.run(p1, free=allp, iters=90)
    return c2, p2, c1

if __name__ == '__main__':
    starts = list(itertools.product((0.8,), (-110, -100, -90, -80), (-30, -22, -14), (80, 100, 120, 140, 160), (0, 1, 2, 3)))
    t = time.time()
    with Pool(11) as pool:
        res = pool.map_async(job, starts).get(timeout=1500)
    res.sort(key=lambda r: r[0])
    print('done in %.0fs; best costs' % (time.time() - t), [round(r[0], 1) for r in res[:6]])
    best = res[0][1]
    tag = '%02d%s' % (fr, '_L' if mirror else '')
    json.dump(dict(cost=res[0][0], p=best, top=[dict(cost=r[0], p=r[1]) for r in res[:5]]), open(os.path.join(HERE, 'fit_%s.json' % tag), 'w'), indent=1)
    m, ref = setup()
    img = cv2.imread(os.path.join(HERE, '..', 'ref_frames', 'f%02d.png' % fr))
    cv2.imwrite(os.path.join(HERE, 'fit_%s.png' % tag), F.overlay(m, best, img, ref))
    print({k: round(v, 3) for k, v in best.items()})
