"""Builds the whole library scene from scratch (shelf, books, hand rig + animation, hearth, props, lights,
camera, render settings) and saves library.blend.

  blender -b -P build_scene.py -- [--render none|preview|final|anim] [--name lookdev_v4] [--frame 94] [--out path.blend]
                                  [--samples N] [--res 1280x720] [--cam hero|hand|fire|wide|rest|nails]
                                  [--skip hand,fire,books,far,props] [--frames 1-204]

Frame 94 is the reference pose (index hooked over the spine top); the action 'grab_book1' on HandRig holds the
whole reach / think / hook / pull animation (frames 1-204, 24 fps).
"""
import sys, os, math, time, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector, Matrix
from b_common import *
import b_shelf, b_books, b_hand, b_fire, b_props, b_light, b_anim

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--render', choices=['none', 'preview', 'final', 'anim'], default='none')
ap.add_argument('--name', default='lookdev_preview')
ap.add_argument('--samples', type=int, default=0)
ap.add_argument('--skip', default='')
ap.add_argument('--frame', type=int, default=b_anim.F_HOOK)
ap.add_argument('--frames', default='')
ap.add_argument('--res', default='')
ap.add_argument('--cam', default='hero')
ap.add_argument('--anim', default='green')        # green | blue
ap.add_argument('--out', default='')              # save path (default blender/library.blend)
args = ap.parse_args(argv)
skip = set(args.skip.split(','))

t0 = time.time()
sc = reset_scene()
C_SHELF = collection('Shelf'); C_BOOKS = collection('Books'); C_HAND = collection('Hand')
C_FIRE = collection('Fireplace'); C_LIGHT = collection('Lights'); C_PROPS = collection('Props')

shelf = b_shelf.build_shelf(C_SHELF)
books = b_books.build_books(C_BOOKS, far='far' not in skip) if 'books' not in skip else {}
if 'props' not in skip:
    props = b_props.build_props(C_PROPS)
hand = b_hand.build_hand(C_HAND) if 'hand' not in skip else None
if 'fire' not in skip:
    fire = b_fire.build_fire(C_FIRE, C_LIGHT)

# ---------------------------------------------------------------- camera (shot-matched to the master reference)
# Fitted from the master: yaw 34 deg to the right, 59 mm lens (f = 1895 px at 1163 px wide), eye at z = 0.322,
# horizon 113 px below the top of the viewport (lens shift), vertical edges stay vertical (no pitch).
HERO = dict(loc=(-0.75, -1.0, 0.322), yaw=-34.0, lens=58.66, shift_y=-0.2102)
CAMS = {
    'hand':  ((0.28, -0.66, 0.31), (0.07, 0.0, 0.25), 60),
    'wide':  ((0.2, -2.6, 0.3), (0.0, 0.0, 0.1), 35),
    'nails': ((0.07, -0.30, 0.48), (0.05, 0.0, 0.28), 85),
    'rest':  ((0.0, -0.55, 0.05), (-0.02, 0.0, 0.12), 50),
    'fire':  ((-0.5, 0.2, 0.0), (-0.8, 2.2, -0.3), 35),
}
cam_d = bpy.data.cameras.new('Cam')
cam = bpy.data.objects.new('Camera', cam_d)
C_LIGHT.objects.link(cam)
sc.camera = cam
cam_d.sensor_width = 36
if args.cam == 'hero':
    CAM_LOC = Vector(HERO['loc'])
    cam.location = CAM_LOC
    cam.rotation_euler = (math.radians(90), 0, math.radians(HERO['yaw']))
    cam_d.lens = HERO['lens']
    cam_d.shift_y = HERO['shift_y']
    if args.res and int(args.res.split('x')[0]) / int(args.res.split('x')[1]) > 1.7 or (not args.res and args.render in ('final', 'anim')):
        # 16:9: keep the master's vertical field of view, add width on both sides
        cam_d.sensor_fit = 'VERTICAL'; cam_d.sensor_height = 24.0
        cam_d.lens = 1895.0 / 715.0 * 24.0
        cam_d.shift_y = -244.5 / 715.0
    CAM_TGT = CAM_LOC + Vector((math.sin(math.radians(-HERO['yaw'])), math.cos(math.radians(HERO['yaw'])), 0))
    if os.environ.get('SENSOR_VERTICAL'):          # 16:9 frame with the same vertical field of view
        pass
else:
    loc, tgt, lens = CAMS[args.cam]
    CAM_LOC, CAM_TGT = Vector(loc), Vector(tgt)
    cam.location = CAM_LOC
    cam.rotation_euler = (CAM_TGT - CAM_LOC).to_track_quat('-Z', 'Y').to_euler()
    cam_d.lens = lens
cam_d.dof.use_dof = False                      # the master is mostly sharp
focus = bpy.data.objects.new('FocusTarget', None)
C_LIGHT.objects.link(focus)
focus.location = Vector((0.10, 0.0, 0.17))
cam_d.dof.focus_object = focus

b_light.build_lights(C_LIGHT)
b_light.setup_render(sc, args)

# ---------------------------------------------------------------- animation (actions grab_green / grab_blue / red_tip)
sc.render.fps = 24
if hand and 'Book1_Code' in books and args.cam == 'hero':
    info = b_anim.build_animation(hand, books, cam, CAM_LOC, args.anim)
    print('ANIMINFO', info)
else:
    sc.frame_start, sc.frame_end = 1, b_anim.F_END['green']
sc.frame_set(args.frame)

bpy.ops.wm.save_as_mainfile(filepath=args.out or os.path.join(BLEND_DIR, 'library.blend'))
print('SCENE BUILT in %.1fs' % (time.time() - t0))

if args.render in ('preview', 'final'):
    t1 = time.time()
    sc.render.filepath = os.path.join(ROOT, 'renders', args.name + '.png')
    bpy.ops.render.render(write_still=True)
    print('RENDER %s took %.1fs' % (sc.render.filepath, time.time() - t1))
elif args.render == 'anim':
    t1 = time.time()
    a, b = (int(v) for v in args.frames.split('-')) if args.frames else (1, sc.frame_end)
    sc.frame_start, sc.frame_end = a, b
    sc.render.filepath = os.path.join(ROOT, 'renders', 'frames', args.name + '_')
    os.makedirs(os.path.dirname(sc.render.filepath), exist_ok=True)
    bpy.ops.render.render(animation=True)
    print('ANIM %d-%d took %.1fs' % (a, b, time.time() - t1))
