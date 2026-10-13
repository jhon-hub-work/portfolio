#!/bin/bash
# fire_stills.sh N [samples] [hero]: close-up (fire only, quick) + hero (full scene, slow: the hand/physics build takes ~6 min)
# at frames 94 and 150, 1280x720, to scratch; then a 2x2 sheet renders/fire_vN.jpg. Pass "quick" as 3rd arg for a
# hero camera on the shelf only (no hand/books), for fast fire-only iterations.
N=$1; SPP=${2:-128}; MODE=${3:-full}
B=/d/Work/Claude/portfolio/library/blender
SC=D:/Work/Claude/portfolio/library/blender/out/fire_stills
mkdir -p $SC; cd $SC
BL=/d/Apps/Blender/blender.exe
SKIP=""; [ "$MODE" = quick ] && SKIP="--skip hand,books,far,props"
$BL -b -P $B/fire_render.py -- --cam hero --frame 94,150 --res 1280x720 --samples $SPP --png $SC/v${N}_hero_{f}.png --scene $B/out/fire_scene.blend $SKIP 2>&1 | grep -E "FIRE_RENDER fr|rror|Traceback"
$BL -b -P $B/fire_render.py -- --cam close --frame 94,150 --res 1280x720 --samples $SPP --skip hand,books,far,props --png $SC/v${N}_close_{f}.png --scene $B/out/fire_scene.blend $FIRE_RENDER_ARGS 2>&1 | grep -E "FIRE_RENDER fr|rror|Traceback"
python - <<PY
from PIL import Image
sc="D:/Work/Claude/portfolio/library/blender/out/fire_stills/"
fs=['v${N}_hero_94','v${N}_close_94','v${N}_hero_150','v${N}_close_150']
ims=[Image.open(sc+f+'.png').convert('RGB') for f in fs]
w,h=ims[0].size
sh=Image.new('RGB',(w*2,h*2))
for i,im in enumerate(ims): sh.paste(im,((i%2)*w,(i//2)*h))
sh.save(r'D:/Work/Claude/portfolio/library/renders/fire_v${N}.jpg',quality=92)
print('sheet saved')
PY
