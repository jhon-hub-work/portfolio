"""sheet.py out.jpg frame:render_graded.jpg [frame:render ...]  -> rows of  GIF | ours | 50% onion  (our render resized to 640x360 per tile, 2x upscaled for the sheet)"""
import sys, cv2, numpy as np, os
H = os.path.dirname(os.path.abspath(__file__))
out = sys.argv[1]; rows = []
for a in sys.argv[2:]:
    fr, path = a.split('=')
    fr = int(fr)
    g = cv2.imread(os.path.join(H, '..', 'ref_frames', 'f%02d.png' % fr))
    o = cv2.imread(path)
    o = cv2.resize(o, (640, 360), interpolation=cv2.INTER_AREA)
    on = cv2.addWeighted(o, 0.5, g, 0.5, 0)
    tiles = []
    for t, name in ((g, 'GIF f%02d' % fr), (o, 'ours'), (on, 'onion 50%')):
        t = cv2.resize(t, (960, 540), interpolation=cv2.INTER_CUBIC)
        cv2.putText(t, name, (14, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2, cv2.LINE_AA)
        tiles.append(t)
    rows.append(np.hstack(tiles))
cv2.imwrite(out, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 92])
print('sheet', out, np.vstack(rows).shape)
