"""Clay test renders for the physics work (Workbench, 640x360, outlines). Not a final render.

  blender -b <scene>.blend -P render_physics.py -- --mode green|blue --frames 1-204 --outdir <dir> [--closeup f1,f2]

Writes <outdir>/<mode>_%04d.png (frame numbers match the scene). With --closeup, also writes
<outdir>/<mode>_contact_f<NNN>.png from a camera placed on the index pad at each frame.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import argparse
import bpy
from mathutils import Vector
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--mode', default='green', choices=['green', 'blue', 'red'])
ap.add_argument('--frames', default='1-204')
ap.add_argument('--outdir', required=True)
ap.add_argument('--closeup', default='')
args = ap.parse_args(argv)

sc = bpy.context.scene
r = sc.render
r.engine = 'BLENDER_WORKBENCH'
r.resolution_x, r.resolution_y, r.resolution_percentage = 640, 360, 100
r.image_settings.file_format = 'PNG'
sh = sc.display.shading
sh.light = 'STUDIO'
sh.color_type = 'SINGLE'
sh.single_color = (0.62, 0.62, 0.6)
sh.show_object_outline = True
sh.object_outline_color = (0.05, 0.05, 0.05)
sh.background_type = 'WORLD'
sc.world = sc.world or bpy.data.worlds.new('W')
sc.world.color = (0.06, 0.06, 0.07)
a, b = (int(v) for v in args.frames.split('-'))
sc.frame_start, sc.frame_end = a, b
os.makedirs(args.outdir, exist_ok=True)
r.filepath = os.path.join(args.outdir, '%s_' % args.mode)
bpy.ops.render.render(animation=True)
print('RENDERED frames %d-%d to %s' % (a, b, args.outdir))

if args.closeup:
    import b_physics as B
    ao = bpy.data.objects['HandRig']
    hand = bpy.data.objects['Hand']
    rig = B.Rig(ao, hand)
    cam = bpy.data.objects.new('CloseCam', bpy.data.cameras.new('CloseCam'))
    sc.collection.objects.link(cam)
    cam.data.lens = 85
    old = sc.camera
    sc.camera = cam
    for fs in args.closeup.split(','):
        f = int(fs)
        sc.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        ev = hand.evaluated_get(dg); me = ev.to_mesh()
        P = np.array([np.array(ev.matrix_world @ v.co) for v in me.vertices])
        ev.to_mesh_clear()
        tgt = P[rig.pads['index']].mean(0)
        nrm = Vector((0.0, -0.35, 0.94)).normalized()          # look down onto the head from the front
        cam.location = Vector(tgt) + nrm * 0.16 + Vector((0.0, -0.10, 0.0))
        d = (Vector(tgt) - cam.location).normalized()
        cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
        r.filepath = os.path.join(args.outdir, '%s_contact_f%03d.png' % (args.mode, f))
        bpy.ops.render.render(write_still=True)
        print('CLOSEUP', f, r.filepath)
    sc.camera = old
