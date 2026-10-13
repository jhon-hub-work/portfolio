"""closeups.py out.jpg  frame=graded.jpg ...  -> per frame row: GIF crop | ours crop (matched regions, 3x)"""
import sys, cv2, numpy as np, os
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
BOX = {5: (0, 100, 330, 330), 14: (60, 80, 400, 310), 28: (60, 30, 400, 260)}
rows = []
for a in sys.argv[2:]:
    fr, path = a.split('='); fr = int(fr)
    g = cv2.imread(os.path.join(H, 'ref_frames', 'f%02d.png' % fr)); o = cv2.imread(path)
    k = o.shape[1] / 640.0
    x0, y0, x1, y1 = BOX[fr]
    gw, gh = 700, int(round(700.0 * (y1 - y0) / (x1 - x0)))
    gc = cv2.resize(g[y0:y1, x0:x1], (gw, gh), interpolation=cv2.INTER_CUBIC)
    oc = cv2.resize(o[int(y0 * k):int(y1 * k), int(x0 * k):int(x1 * k)], (gw, gh), interpolation=cv2.INTER_AREA)
    rows.append(np.hstack([gc, oc]))
w = max(r.shape[1] for r in rows)
out = np.vstack(rows)
cv2.imwrite(sys.argv[1], out, [cv2.IMWRITE_JPEG_QUALITY, 92])
print(out.shape)
