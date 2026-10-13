import sys, bpy
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=sys.argv[sys.argv.index('--')+1])
ob = bpy.data.objects['Book3_Untold']
print('V2 base loc', tuple(ob.location), 'rotmode', ob.rotation_mode, tuple(ob.rotation_quaternion) if ob.rotation_mode=='QUATERNION' else tuple(ob.rotation_euler))
ad = ob.animation_data
print('V2 tracks', [(t.name, t.mute) for t in ad.nla_tracks], 'action', ad.action)
