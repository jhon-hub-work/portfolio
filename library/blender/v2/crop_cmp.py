import sys
from PIL import Image
# crop_cmp.py <ours.jpg> <out.png> x0 y0 x1 y1   (box in 640x360 GIF coordinates)
src,out=sys.argv[1],sys.argv[2]; x0,y0,x1,y1=[int(v) for v in sys.argv[3:7]]
g=Image.open('ref_frames/f01.png').convert('RGB')
o=Image.open(src).convert('RGB').resize((640,360),Image.LANCZOS) if False else Image.open(src).convert('RGB')
s=o.width/640
oc=o.crop((int(x0*s),int(y0*s),int(x1*s),int(y1*s)))
gc=g.crop((x0,y0,x1,y1))
W=int((x1-x0)*3); H=int((y1-y0)*3)
im=Image.new('RGB',(W*2+8,H))
im.paste(gc.resize((W,H),Image.LANCZOS),(0,0)); im.paste(oc.resize((W,H),Image.LANCZOS),(W+8,0))
im.save(out)
