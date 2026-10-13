"""crop.py out.jpg frame render_graded.jpg [x0 y0 x1 y1 in 640x360 coords] -> GIF crop | ours crop (both 3x)"""
import sys, cv2, numpy as np, os
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
out, fr, path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
box = [int(v) for v in sys.argv[4:8]] if len(sys.argv) >= 8 else {5: (0, 100, 330, 330), 14: (60, 80, 400, 310), 28: (60, 80, 400, 310)}[fr]
g = cv2.imread(os.path.join(H, 'ref_frames', 'f%02d.png' % fr)); o = cv2.imread(path)
o = cv2.resize(o, (640, 360), interpolation=cv2.INTER_AREA) if o.shape[1] != 640 else o
x0, y0, x1, y1 = box
sc = 3
def c(im, interp):
    return cv2.resize(im[y0:y1, x0:x1], None, fx=sc, fy=sc, interpolation=interp)
# our crop from the full-res render for detail
of = cv2.imread(path); k = of.shape[1] / 640.0
oc = cv2.resize(of[int(y0 * k):int(y1 * k), int(x0 * k):int(x1 * k)], ((x1 - x0) * sc, (y1 - y0) * sc), interpolation=cv2.INTER_AREA)
gc = c(g, cv2.INTER_CUBIC)
cv2.imwrite(out, np.hstack([gc, oc]), [cv2.IMWRITE_JPEG_QUALITY, 92])
