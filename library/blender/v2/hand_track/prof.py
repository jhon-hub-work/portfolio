import sys, time, numpy as np, cv2
sys.path.insert(0,'.')
import fit2 as F, refdata as R
m=F.Model(); fr=14
ref=F.RefFrame(R.skin(fr), R.SLEEVE[fr], R.TIPS[fr]); fit=F.Fitter(m,ref)
p=F.default_pose((219,238),0.70)
vec=np.array([p[k] for k in F.NAMES])
def T(f,n=5):
    f(); t=time.time()
    for _ in range(n): f()
    return (time.time()-t)/n*1000
print('skin fk', T(lambda: m.skin(p)))
X=m.skin(p); px=F.project(X)
print('raster skin', T(lambda: F.raster(px,m.Tm)))
sk=F.raster(px,m.Tm)
print('chamfer', T(lambda: F.chamfer(sk,ref,'skin')))
print('sleeve', T(lambda: F.raster(F.project(m.sleeve(p)),m.ST)))
print('resid', T(lambda: fit.residual(vec)))
