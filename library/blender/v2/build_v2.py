"""Builds the V2 library lookdev scene (GIF look) and saves v2/library_v2.blend.

  blender -b -P build_v2.py -- [--hand] [--skip fire,other] [--res 640x360] [--samples 64] [--render still|none] [--out x.png]
                               [--out-blend path.blend]

Pre-step (system python):  python -I make_foil_v2.py   (hero spine foil + filler masks -> v2/foil)
"""
import sys, os, math, time, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import bpy
from b_common import collection, reset_scene
import v2_cfg as C
import v2_shelf, v2_books, v2_room, v2_cam, v2_render

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--hand', action='store_true')
ap.add_argument('--skip', default='')
ap.add_argument('--res', default='640x360')
ap.add_argument('--samples', type=int, default=64)
ap.add_argument('--render', default='none')
ap.add_argument('--out', default='')
ap.add_argument('--out-blend', default=os.path.join(HERE, 'library_v2.blend'))
ap.add_argument('--exposure', type=float, default=0.0)
args = ap.parse_args(argv)
skip = set(args.skip.split(','))

t0 = time.time()
sc = reset_scene()
C_SHELF = collection('Shelf'); C_BOOKS = collection('Books'); C_ROOM = collection('Room')
C_LIGHT = collection('Lights'); C_HAND = collection('Hand_Rig_Hidden'); C_CAM = collection('Camera')

v2_shelf.build_shelf(C_SHELF)
heroes = v2_books.hero_books(C_BOOKS)
red_min_x = heroes.pop('_red_min_x')
fill, n = v2_books.filler_books(C_BOOKS, red_min_x)
if 'other' not in skip:
    v2_books.other_shelves(C_BOOKS, n)
room = v2_room.build_room(C_ROOM, C_LIGHT)
v2_room.build_lights(C_LIGHT)
cam, fo = v2_cam.build_camera(C_CAM)
v2_cam.drift(cam, fo)
if 'fire' not in skip:
    v2_cam.animate_fire(room)
w, h = (int(v) for v in args.res.split('x'))
v2_render.setup_render(sc, w, h, args.samples, exposure=args.exposure)
print('BUILD core %.1fs' % (time.time() - t0))

if args.hand:
    import b_hand
    hand = b_hand.build_hand(C_HAND)
    def flat(v):
        return [o for x in v for o in flat(x)] if isinstance(v, (list, tuple)) else ([v] if hasattr(v, 'hide_render') else [])
    for ob in flat(list(hand.values())):
        ob.hide_render = True
        ob.hide_viewport = True
    C_HAND.hide_render = True
    C_HAND.hide_viewport = True
    print('HAND built + hidden')
sc.frame_set(1)
bpy.ops.wm.save_as_mainfile(filepath=args.out_blend)
print('SCENE BUILT in %.1fs -> %s' % (time.time() - t0, args.out_blend))

if args.render == 'still':
    t1 = time.time()
    sc.render.filepath = args.out or os.path.join(C.RENDERS, '_v2_dev.png')
    bpy.ops.render.render(write_still=True)
    print('RENDER %s took %.1fs' % (sc.render.filepath, time.time() - t1))
