"""Side-by-side of a render and a GIF frame.  D:/Work/Claude/.venvs/sci/Scripts/python.exe compare_v2.py <render> <out.jpg> [gif_frame=1] [mode]
mode: side (default, GIF left / ours right, both 960 wide) | blend (50% overlay) | grid (side + blend stacked)"""
import sys, os
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
src, out = sys.argv[1], sys.argv[2]
fr = int(sys.argv[3]) if len(sys.argv) > 3 else 1
mode = sys.argv[4] if len(sys.argv) > 4 else 'side'
W, H = 960, 540
g = Image.open(os.path.join(HERE, 'ref_frames', 'f%02d.png' % fr)).convert('RGB').resize((W, H), Image.LANCZOS)
o = Image.open(src).convert('RGB').resize((W, H), Image.LANCZOS)
if mode == 'side':
    im = Image.new('RGB', (W * 2 + 8, H), (0, 0, 0))
    im.paste(g, (0, 0)); im.paste(o, (W + 8, 0))
    d = ImageDraw.Draw(im)
    d.text((8, 6), 'GIF f%02d' % fr, fill=(255, 255, 255)); d.text((W + 16, 6), 'ours', fill=(255, 255, 255))
elif mode == 'blend':
    im = Image.blend(g, o, 0.5)
else:
    a = Image.new('RGB', (W * 2 + 8, H), (0, 0, 0)); a.paste(g, (0, 0)); a.paste(o, (W + 8, 0))
    b = Image.blend(g, o, 0.5)
    im = Image.new('RGB', (W * 2 + 8, H * 2 + 8), (0, 0, 0)); im.paste(a, (0, 0)); im.paste(b, (0, H + 8))
im.save(out, quality=92)
print('compare ->', out, im.size)
