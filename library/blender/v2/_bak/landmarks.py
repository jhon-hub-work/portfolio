import sys, numpy as np
from PIL import Image
g=np.asarray(Image.open('ref_frames/f01.png').convert('RGB')).astype(int)
o=Image.open(sys.argv[1]).convert('RGB'); s=o.width/640; o=np.asarray(o.resize((640,360),Image.LANCZOS)).astype(int)
pts={'end post':(248,200),'dark above books':(320,40),'wall top-left':(30,60),'blue spine':(374,150),'near tan':(540,150),'tan(400)':(400,150),
'blue2(487)':(487,150),'plank top':(340,300),'right post':(615,200),'fire core':(95,215),'firebox orange':(30,230),'mantel band':(60,125),'lintel':(60,140),'stone col':(180,200),'plinth':(60,325),'lower books':(330,340),'green right':(585,120)}
print('%-18s %-16s %-16s'%('landmark','GIF','ours'))
for k,(x,y) in pts.items():
    a=g[y-3:y+4,x-3:x+4].reshape(-1,3).mean(0).round().astype(int); b=o[y-3:y+4,x-3:x+4].reshape(-1,3).mean(0).round().astype(int)
    print('%-18s %-16s %-16s'%(k,tuple(a),tuple(b)))
