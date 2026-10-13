# png -> webp for every rendered page, plus manifest.json -> assets/library/pages
import glob, os, shutil, sys
from PIL import Image
Q = int(sys.argv[1]) if len(sys.argv) > 1 else 80
OUT = 'D:/Work/Claude/portfolio/assets/library/pages/'
os.makedirs(OUT, exist_ok=True)
tot = 0
for f in sorted(glob.glob('out/*.png')):
    n = os.path.basename(f)[:-4]
    Image.open(f).convert('RGB').save(OUT + n + '.webp', quality=Q, method=6)
    sz = os.path.getsize(OUT + n + '.webp'); tot += sz
    print(n, sz // 1024, 'KB')
shutil.copy('out/manifest.json', OUT + 'manifest.json')
print('total', tot // 1024, 'KB')
