"""Quick check of the animation path: strips green.blend to rig + hand + books, builds the NLA clips, exports a GLB.
  blender -b work/green.blend -P export_test.py -- --out work/test_anim.glb
"""
import sys, os, json, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from exp_common import *
import anim_build

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--out', default=os.path.join(WORK, 'test_anim.glb'))
a = ap.parse_args(argv)

sc = bpy.context.scene
keep = set(['HandRig', 'Camera'] + HAND_PARTS + BOOKS + [b + '_pages' for b in BOOKS])
for ob in list(bpy.data.objects):
    if ob.name not in keep:
        bpy.data.objects.remove(ob, do_unlink=True)
rig = bpy.data.objects['HandRig']
rig.animation_data_clear()
for ob in bpy.data.objects:
    if ob.type == 'MESH':
        ob.animation_data_clear()
        for c in list(ob.constraints):
            ob.constraints.remove(c)
rig.data.pose_position = 'POSE'
clips = anim_build.load_clips()
books = {n: bpy.data.objects[n] for n in BOOKS}
info = anim_build.build(rig, books, clips)
rna = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
print('GLTFPROPS', [k for k in rna if k.startswith('export_anim') or 'nla' in k or 'sampl' in k or 'skin' in k or 'frame' in k or 'optim' in k])
sc.frame_set(-10)          # outside every strip: node rest transforms = the frame-1 rest pose set by anim_build
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=a.out, export_format='GLB', use_selection=True, export_animations=True,
                          export_animation_mode='NLA_TRACKS', export_force_sampling=True, export_skins=True, export_apply=False,
                          export_cameras=True, export_lights=False, export_yup=True, export_image_format='NONE',
                          export_materials='NONE', export_extras=True)
print('EXPORT_TEST done', a.out)
