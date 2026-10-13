"""Fire test renders: builds the scene through build_scene.py, then renders a still or a short close-up clip.

  blender -b -P fire_render.py -- --cam hero|close --frame 94 --png D:\\path\\fire_v1.jpg [--res 1280x720] [--samples 64]  (--frame 94,150 --png x_{f}.png for several frames)
                                  [--skip hand,books,far,props] [--frames 1-96 --png-dir D:\\path\\frames]
Run it from a scratch directory (Mantaflow drops waveletNoiseTile.bin in the working directory).
Saves the scene as blender/out/fire_scene.blend, never library.blend."""
import sys, os, math, time, runpy, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--cam', default='hero')
ap.add_argument('--frame', default='94')                 # one frame, or 94,150 with {f} in --png
ap.add_argument('--frames', default='')
ap.add_argument('--png', default='')
ap.add_argument('--png-dir', default='')
ap.add_argument('--res', default='1280x720')
ap.add_argument('--samples', type=int, default=64)
ap.add_argument('--skip', default='')
ap.add_argument('--dist', type=float, default=1.2)       # close cam: metres from the fire
ap.add_argument('--lens', type=float, default=40.0)
ap.add_argument('--camz', type=float, default=0.0)       # close cam: height above the fire centre
ap.add_argument('--aim', type=float, default=0.30)       # close cam: aim height in rig units
ap.add_argument('--aimx', type=float, default=0.0)       # close cam: aim sideways in rig units (+ = right)
ap.add_argument('--scene', default=os.path.join(HERE, 'out', 'fire_scene.blend'))
ap.add_argument('--anim', default='green')
a = ap.parse_args(argv)

bs = ['--cam', 'hero', '--res', a.res, '--samples', str(a.samples), '--out', a.scene, '--anim', a.anim]
if a.skip:
    bs += ['--skip', a.skip]
sys.argv = ['build_scene.py', '--'] + bs
t0 = time.time()
runpy.run_path(os.path.join(HERE, 'build_scene.py'), run_name='__main__')
print('FIRE_RENDER scene ready in %.1fs' % (time.time() - t0))

sc = bpy.context.scene
if a.cam == 'close':
    rig = bpy.data.objects['FireRig']
    bpy.context.view_layer.update()
    fwd = rig.matrix_world.to_3x3() @ Vector((0, 1, 0))      # rig +Y points into the fireplace
    fwd.z = 0
    fwd.normalize()
    tgt = rig.matrix_world @ Vector((a.aimx, 0.0, a.aim))
    cam = sc.camera
    cam.location = tgt - fwd * a.dist + Vector((0, 0, a.camz))
    cam.rotation_euler = (tgt - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cd = cam.data
    cd.sensor_fit = 'AUTO'; cd.sensor_width = 36; cd.shift_x = cd.shift_y = 0.0
    cd.lens = a.lens
    cd.dof.use_dof = False

print('FIRE_RENDER view transform', sc.view_settings.view_transform, sc.view_settings.look, 'res', sc.render.resolution_x, sc.render.resolution_y, 'spp', sc.cycles.samples)
t1 = time.time()
if a.frames:
    f0, f1 = (int(v) for v in a.frames.split('-'))
    sc.render.image_settings.file_format = 'PNG'
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(a.png_dir, 'f%04d.png' % f)
        bpy.ops.render.render(write_still=True)
    print('FIRE_RENDER clip %d-%d took %.1fs (%.1fs/frame)' % (f0, f1, time.time() - t1, (time.time() - t1) / (f1 - f0 + 1)))
else:
    for fr in (int(v) for v in a.frame.split(',')):
        sc.frame_set(fr)
        out = (a.png or os.path.join(HERE, 'out', 'fire_test_{f}.png')).replace('{f}', str(fr))
        sc.render.filepath = out
        if out.lower().endswith('.jpg'):
            sc.render.image_settings.file_format = 'JPEG'; sc.render.image_settings.quality = 94
        t2 = time.time()
        bpy.ops.render.render(write_still=True)
        print('FIRE_RENDER frame %d took %.1fs -> %s' % (fr, time.time() - t2, out))
