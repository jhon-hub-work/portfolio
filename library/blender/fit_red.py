import numpy as np
from scipy.optimize import least_squares
C=np.array([-0.75,-1.0,0.322]); yaw=np.radians(34.0); f=1895.0; px,py=581.5,113.0
def proj(P):
    d=P-C
    ax=np.array([np.sin(yaw),np.cos(yaw),0]); rt=np.array([np.cos(yaw),-np.sin(yaw),0])
    z=d@ax; x=d@rt; y=d[2]
    return np.array([px+f*x/z, py-f*y/z])
def rot(rx,ry,rz):
    cx,sx=np.cos(rx),np.sin(rx); cy,sy=np.cos(ry),np.sin(ry); cz,sz=np.cos(rz),np.sin(rz)
    Rx=np.array([[1,0,0],[0,cx,-sx],[0,sx,cx]]); Ry=np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]]); Rz=np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])
    return Rz@Ry@Rx
t,d,h=0.074,0.205,0.305
corners={'head_front':(-t/2,0,h),'head_back':(t/2,0,h),'bot_front':(-t/2,0,0),'bot_fore':(-t/2,d,0)}
img={'head_front':(647,223-35),'head_back':(700,245-35),'bot_front':(490,632-35),'bot_fore':(425,570-35)}
def res(p):
    R=rot(*p[:3]); T=p[3:]
    out=[]
    for k,c in corners.items():
        out+=list(proj(R@np.array(c)+T)-np.array(img[k]))
    # keep bottom corners on the plank
    for k in ('bot_front','bot_fore'):
        out.append(4000*((R@np.array(corners[k])+T)[2]-0.0))
    return out
best=None
for rz0 in np.radians([0,45,90,-45,-90]):
  for ry0 in np.radians([0,15,30]):
    p0=np.array([0,ry0,rz0,-0.1,0.05,0.0])
    r=least_squares(res,p0)
    if best is None or r.cost<best.cost: best=r
p=best.x
print("cost",best.cost,"euler deg",np.degrees(p[:3]),"loc",p[3:])
R=rot(*p[:3])
for k,c in corners.items(): print(k, proj(R@np.array(c)+p[3:]), img[k])
