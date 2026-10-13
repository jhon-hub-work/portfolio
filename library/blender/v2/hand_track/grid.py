import cv2, numpy as np, sys, os
H=os.path.dirname(os.path.abspath(__file__))
def grid(src, box, k, out, step=20, pts=None):
    """box=(x0,y0,x1,y1) in 640x360 coords; draws labelled grid; pts: dict name->(x,y) overlay."""
    im=cv2.imread(src) if isinstance(src,str) else src
    x0,y0,x1,y1=box
    c=im[y0:y1,x0:x1]
    c=cv2.resize(c,None,fx=k,fy=k,interpolation=cv2.INTER_CUBIC)
    for x in range((x0//step+1)*step,x1,step):
        X=(x-x0)*k; cv2.line(c,(X,0),(X,c.shape[0]),(255,255,255) if x%100==0 else (200,200,200),1)
        cv2.putText(c,str(x),(X+2,12),cv2.FONT_HERSHEY_SIMPLEX,0.4,(0,255,255),1)
    for y in range((y0//step+1)*step,y1,step):
        Y=(y-y0)*k; cv2.line(c,(0,Y),(c.shape[1],Y),(255,255,255) if y%100==0 else (200,200,200),1)
        cv2.putText(c,str(y),(2,Y-2),cv2.FONT_HERSHEY_SIMPLEX,0.4,(0,255,255),1)
    if pts:
        for n,(x,y) in pts.items():
            X,Y=int((x-x0)*k),int((y-y0)*k)
            cv2.circle(c,(X,Y),4,(0,0,255),-1); cv2.putText(c,n,(X+5,Y-5),cv2.FONT_HERSHEY_SIMPLEX,0.45,(0,255,0),1)
    cv2.imwrite(out,c)
if __name__=='__main__':
    fr=int(sys.argv[1]); box=tuple(int(v) for v in sys.argv[2].split(',')); k=int(sys.argv[3])
    grid(os.path.join(H,'..','ref_frames','f%02d.png'%fr),box,k,os.path.join(H,'g_f%02d.png'%fr))
