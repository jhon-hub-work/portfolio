import sys, time, math, numpy as np, cv2
sys.path.insert(0,'.')
import fit2 as F, refdata as R
m=F.Model()
print('tips idx', m.tipv)
fr=14
ref=F.RefFrame(R.skin(fr), R.SLEEVE[fr], R.TIPS[fr])
fit=F.Fitter(m,ref)
p=F.default_pose((219,238),0.70)
t=time.time(); r=fit.residual(np.array([p[k] for k in F.NAMES])); print('resid eval %.1f ms, n=%d, cost %.1f'%((time.time()-t)*1000,len(r),0.5*(r**2).sum()))
img=cv2.imread('../ref_frames/f%02d.png'%fr)
cv2.imwrite('init_%02d.png'%fr, F.overlay(m,p,img,ref))
