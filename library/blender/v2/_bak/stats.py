import sys, numpy as np, cv2
def lum(p):
    im=cv2.imread(p,cv2.IMREAD_UNCHANGED)[...,:3][...,::-1].astype(float)
    im/= 65535.0 if im.max()>255 else 255.0
    im=cv2.resize(im,(640,360),interpolation=cv2.INTER_AREA)
    return im
for p in sys.argv[1:]:
    im=lum(p) if not p.endswith('.png') or 'ref_frames' not in p else lum(p)
    l=0.2126*im[...,0]+0.7152*im[...,1]+0.0722*im[...,2]
    print(p.split('/')[-1],'mean rgb',(im.mean((0,1))*255).round(0),'mean lum %.3f'%l.mean(),'pct1,5,25,50,75,95,99',np.percentile(l,[1,5,25,50,75,95,99]).round(3))
