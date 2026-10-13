import sys, json, numpy as np
sys.path.insert(0,'.')
import fit2 as F, refdata as R
fr=int(sys.argv[1]); d=json.load(open('fit_%02d.json'%fr)); p=d['p']
m=F.Model(); ref=F.RefFrame(R.skin(fr),R.SLEEVE[fr],R.TIPS[fr]); fit=F.Fitter(m,ref); fit.free=list(F.NAMES); fit.fixed=dict(p)
X=m.skin(p); px=F.project(X)
print('s',round(p['s'],3),'wrist',[round(p[k],3) for k in ('tx','ty','tz')],'roll',round(p['roll']),'elev',round(p['elev']),'azim',round(p['azim']))
print('tip px',{n:px[i].round(0).tolist() for n,i in zip(m.tip_names,m.tip_idx)}, 'tip y',X[m.tip_idx,1].round(3))
vec=np.array([p[k] for k in F.NAMES]); 
sk=F.raster(px,m.Tm); r1,r2=F.chamfer(sk,ref,'skin'); 
print('skin chamfer ref->model mean %.2f max %.1f ; model->ref mean %.2f max %.1f'%(r1.mean(),r1.max(),r2.mean(),r2.max()))
sl=F.raster(F.project(m.sleeve(p)),m.ST); s1,s2=F.chamfer(sl,ref,'sleeve'); print('sleeve chamfer %.2f %.2f'%(s1.mean(),s2.mean()))
q=np.clip(np.round(px[m.hand_vis]*ref.ss).astype(int),[0,0],[1279,719]); o=ref.out_skin[q[:,1],q[:,0]]; print('verts outside ref mask: %d/%d, mean outside dist %.1f'%((o>1.5).sum(),len(o),o[o>1.5].mean() if (o>1.5).any() else 0))
