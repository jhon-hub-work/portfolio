"""Build one V2 grab scene: hand + books animated for ONE mode, saved as library_v2_<mode>.blend.

  blender -b library_v2.blend -P v2_grab.py -- --mode green|blue|red [--out path.blend] [--yaw DEG]

Run green first (blue / red start from its cached grip in v2/cache_v2). PHYS_SEARCH=1 forces the grip search again.
The hand rig is built (and hidden) in library_v2.blend by build_v2.py --hand. Here it is shown, placed on the V2 green
book (V1 hook pose shifted onto the V2 green spine), animated by v2_anim / v2_physics (V1 method, V2 geometry), the
camera is frozen at the hero pose (frame 1 of the drift) and the fire flicker is made to loop (Cycles modifier).
Put-backs are the same blend played backwards by render_hands.py (END -> 78, then 56 -> 1, 2.5x)."""
import sys, os, math, argparse
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..'))
import bpy
from mathutils import Vector, Matrix
import v2_cfg as C
print('imported cfg', flush=True)
import v2_anim
print('imported anim', flush=True)

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--mode', default='green', choices=['green', 'blue', 'red'])
ap.add_argument('--out', default='')
ap.add_argument('--gap_right', type=float, default=0.0, help='mm: move all filler books right of green to the right (room for the right-hand fingers)')
ap.add_argument('--gap_left', type=float, default=0.0, help='mm: move green and everything right of it to the right (room for the thumb between blue and green)')
ap.add_argument('--hand_scale', type=float, default=1.1, help='world scale of the hand rig (V1: 1.354). Scaled about the index fingertip so the hook pose stays on the book head')
ap.add_argument('--yaw', type=float, default=-15.0, help='turn the whole green hook pose about the green head (deg) to steer the arm')
args = ap.parse_args(argv)
sc = bpy.context.scene

# ---- hand visible
print('start', flush=True)
for o in bpy.data.objects:
    if o.name == 'Hand' or o.name.startswith(('Nail_', 'Cuff_', 'HandRig')):
        o.hide_render = False; o.hide_viewport = False
hc = bpy.data.collections['Hand_Rig_Hidden']
hc.hide_render = False; hc.hide_viewport = False
for lc in bpy.context.view_layer.layer_collection.children:
    if lc.name == 'Hand_Rig_Hidden':
        lc.hide_viewport = False; lc.exclude = False

# ---- fire flicker loops (keys cover frames 1..120 only), camera frozen at the hero pose (frame 1)
sc.frame_set(1)
cam = bpy.data.objects['Camera']
loc, rot = cam.location.copy(), cam.rotation_euler.copy()
cam.animation_data_clear()
cam.location, cam.rotation_euler = loc, rot


def fcurves(act):
    if hasattr(act, 'fcurves'):
        return list(act.fcurves)
    return [fc for lay in act.layers for st in lay.strips for cb in st.channelbags for fc in cb.fcurves]


n = 0
for act in bpy.data.actions:
    for fc in fcurves(act):
        fc.modifiers.new('CYCLES'); n += 1
print('cycles modifiers on', n, 'fcurves', flush=True)

# ---- optional extra gaps beside green (the packed V2 shelf has 2 mm on its right, 20 mm on its left)
if args.gap_left:
    for o in bpy.data.objects:
        if o.name.startswith(('FillR_', 'Book2_Moving')):
            o.location.x += args.gap_left / 1000.0
    C.GREEN_X0 += args.gap_left / 1000.0
    print('moved green + FillR_* by', args.gap_left, 'mm', flush=True)
if args.gap_right:
    for o in bpy.data.objects:
        if o.name.startswith('FillR_'):
            o.location.x += args.gap_right / 1000.0
    print('moved FillR_* by', args.gap_right, 'mm', flush=True)

# ---- hand placement: V1 green hook pose shifted onto the V2 green spine (+ optional yaw about the green head)
ao = bpy.data.objects['HandRig']
g_v1 = 0.121 + 0.060 / 2
g_v2 = C.GREEN_X0 + C.HERO['Book2_Moving']['t'] / 2   # (after --gap_left if any)
M = Matrix.Translation(Vector((g_v2 - g_v1, 0, 0))) @ ao.matrix_world
if abs(args.yaw) > 1e-6:
    piv = Vector((g_v2, C.GREEN_Y + 0.02, C.HERO['Book2_Moving']['h']))
    M = Matrix.Translation(piv) @ Matrix.Rotation(math.radians(args.yaw), 4, 'Z') @ Matrix.Translation(-piv) @ M
ao.matrix_world = M
bpy.context.view_layer.update()
if args.hand_scale:
    k = args.hand_scale / ao.matrix_world.to_scale()[0]
    piv = ao.matrix_world @ ao.pose.bones['index.03'].tail          # index fingertip at the hook pose
    ao.matrix_world = Matrix.Translation(piv) @ Matrix.Scale(k, 4) @ Matrix.Translation(-piv) @ ao.matrix_world
    print('hand scale ->', ao.matrix_world.to_scale()[0], flush=True)
books = {k: bpy.data.objects[k] for k in ('Book1_Code', 'Book2_Moving', 'Book3_Untold')}
hand = {'mesh': bpy.data.objects['Hand'], 'rig': ao}
bpy.context.view_layer.update()
print('placed', flush=True)

info = v2_anim.build_animation(hand, books, cam, None, args.mode)
print('ANIMINFO', info)
sc.render.fps = 24
sc.frame_set(1)
out = args.out or os.path.join(HERE, 'library_v2_%s.blend' % args.mode)
bpy.ops.wm.save_as_mainfile(filepath=out)
print('SAVED', out)
