"""GrabCut refinement of a hand-drawn rough polygon -> skin mask. python seg.py <frame> [rough json key]"""
import cv2, numpy as np, json, os, sys
H=os.path.dirname(os.path.abspath(__file__)); R=os.path.join(H,'..','ref_frames')
def grabcut(img, poly, band=7, iters=6):
    m=np.zeros(img.shape[:2],np.uint8)
    p=np.array(poly,np.int32)
    cv2.fillPoly(m,[p],255)
    k=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(2*band+1,2*band+1))
    sure_fg=cv2.erode(m,k); outer=cv2.dilate(m,k)
    gc=np.full(img.shape[:2],cv2.GC_BGD,np.uint8)
    gc[outer>0]=cv2.GC_PR_BGD
    gc[m>0]=cv2.GC_PR_FGD
    gc[sure_fg>0]=cv2.GC_FGD
    bgd=np.zeros((1,65),np.float64); fgd=np.zeros((1,65),np.float64)
    sm=cv2.bilateralFilter(img,7,30,5)
    cv2.grabCut(sm,gc,None,bgd,fgd,iters,cv2.GC_INIT_WITH_MASK)
    out=((gc==cv2.GC_FGD)|(gc==cv2.GC_PR_FGD)).astype(np.uint8)*255
    out=cv2.morphologyEx(out,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(3,3)))
    return out, m
if __name__=='__main__':
    fr=int(sys.argv[1]); rough=json.load(open(os.path.join(H,'rough.json')))[str(fr)]
    img=cv2.imread(os.path.join(R,'f%02d.png'%fr))
    out,m=grabcut(img,rough['skin'])
    cv2.imwrite(os.path.join(H,'skin_%02d.png'%fr),out)
    ov=img.copy()
    cnt,_=cv2.findContours(out,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(ov,cnt,-1,(0,255,0),1)
    cnt2,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(ov,cnt2,-1,(0,0,255),1)
    x0,y0,x1,y1=[int(v) for v in sys.argv[2].split(',')] if len(sys.argv)>2 else (0,0,640,360)
    c=cv2.resize(ov[y0:y1,x0:x1],None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC)
    cv2.imwrite(os.path.join(H,'seg_%02d.png'%fr),c)
