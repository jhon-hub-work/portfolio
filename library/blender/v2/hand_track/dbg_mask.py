import sys, json, numpy as np, cv2
sys.path.insert(0, '.')
import fit2 as F, refdata as R
fr=14; L=True
p=json.load(open('fit_%02d_L.json'%fr))['p']
m=F.Model(mirror=L); ref=F.RefFrame(R.skin(fr),R.SLEEVE[fr],R.TIPS[fr])
px=F.project(m.skin(p)); sk=F.raster(px,m.Tm)
img=np.zeros((720,1280,3),np.uint8)
img[...,2]=ref.skin; img[...,1]=sk
cv2.imwrite('dbg_mask.png', img[100:600, 300:900])
print((sk>0).sum(), (ref.skin>0).sum(), len(m.Tm), len(m.T))
