"""Hand+sleeve masks from the GIF frames: background = per-pixel median of f01,f02 (no hand), diff + colour rules.
Writes hand_track/mask_all_NN.png (hand+sleeve), mask_skin_NN.png, mask_sleeve_NN.png and masks_sheet.jpg"""
import numpy as np, cv2, os, glob
H=os.path.dirname(os.path.abspath(__file__)); R=os.path.join(H,'..','ref_frames')
fr=[cv2.imread(os.path.join(R,'f%02d.png'%i)) for i in range(1,31)]
bg=np.mean([fr[0].astype(np.float32),fr[1].astype(np.float32)],0)
print('f01-f02 diff max', np.abs(fr[0].astype(float)-fr[1]).max(), 'mean', np.abs(fr[0].astype(float)-fr[1]).mean())
out=[]
for i,f in enumerate(fr):
    d=np.abs(f.astype(np.float32)-bg).max(2)
    out.append(d)
np.save(os.path.join(H,'diff.npy'),np.array(out))
# debug sheet of diff
tiles=[]
for i in range(30):
    d=np.clip(out[i]*4,0,255).astype(np.uint8)
    t=cv2.cvtColor(cv2.resize(d,(320,180)),cv2.COLOR_GRAY2BGR)
    cv2.putText(t,'f%02d'%(i+1),(5,15),cv2.FONT_HERSHEY_SIMPLEX,0.5,(0,255,255),1)
    tiles.append(t)
rows=[np.hstack(tiles[r*6:(r+1)*6]) for r in range(5)]
cv2.imwrite(os.path.join(H,'diff_sheet.jpg'),np.vstack(rows))
