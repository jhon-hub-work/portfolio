"""Compose review contact sheets from PNG/JPG tiles (cv2).

  python sheet_compose.py out.jpg --cols 4 --w 480 [--title "text"] tile1.png:label1 tile2.png:label2 ...
Each tile is resized to width --w (aspect kept), labelled in the top-left corner; rows are filled left to right.
Crop a tile with  path.png[x0,y0,x1,y1]:label  (pixel box in the source image)."""
import sys, re
import numpy as np, cv2

args = sys.argv[1:]
out = args.pop(0)
opt = {'--cols': 4, '--w': 480, '--title': ''}
rest = []
i = 0
while i < len(args):
    if args[i] in opt:
        opt[args[i]] = type(opt[args[i]])(args[i + 1]); i += 2
    else:
        rest.append(args[i]); i += 1
tiles = []
for spec in rest:
    m = re.match(r'^(.*?)(?:\[(\d+),(\d+),(\d+),(\d+)\])?(?::(.*))?$', spec)
    path, x0, y0, x1, y1, label = m.groups()
    im = cv2.imread(path)
    if im is None:
        im = np.zeros((270, 480, 3), np.uint8); label = (label or path) + ' (missing)'
    if x0 is not None:
        im = im[int(y0):int(y1), int(x0):int(x1)]
    w = opt['--w']; h = int(im.shape[0] * w / im.shape[1])
    im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    if label:
        cv2.rectangle(im, (0, 0), (min(w, 12 + 9 * len(label)), 22), (0, 0, 0), -1)
        cv2.putText(im, label, (6, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
    tiles.append(im)
cols = opt['--cols']
th = max(t.shape[0] for t in tiles)
rows = []
for r in range(0, len(tiles), cols):
    row = [np.pad(t, ((0, th - t.shape[0]), (0, 0), (0, 0))) for t in tiles[r:r + cols]]
    row += [np.zeros_like(row[0])] * (cols - len(row))
    rows.append(np.hstack(row))
sheet = np.vstack(rows)
if opt['--title']:
    bar = np.zeros((28, sheet.shape[1], 3), np.uint8)
    cv2.putText(bar, opt['--title'], (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
    sheet = np.vstack([bar, sheet])
cv2.imwrite(out, sheet, [cv2.IMWRITE_JPEG_QUALITY, 90])
print('wrote', out, sheet.shape)
