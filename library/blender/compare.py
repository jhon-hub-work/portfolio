"""compare.py render.png out_prefix : master (viewport crop) vs render -> side-by-side and 50% blend (PIL)."""
import sys
from PIL import Image
m = Image.open(r"D:\Work\Claude\portfolio\library\reference\master.jpg").convert('RGB').crop((0, 35, 1163, 750))
r = Image.open(sys.argv[1]).convert('RGB')
if r.size != m.size:
    r = r.resize(m.size, Image.LANCZOS)
pre = sys.argv[2]
sbs = Image.new('RGB', (m.width * 2, m.height)); sbs.paste(m, (0, 0)); sbs.paste(r, (m.width, 0))
sbs.save(pre + '_sbs.jpg', quality=92)
Image.blend(m, r, 0.5).save(pre + '_blend.jpg', quality=92)
print('ok')
