import bpy
sc=bpy.context.scene
print('SCENE', sc.frame_start, sc.frame_end, sc.render.resolution_x, sc.render.resolution_y, sc.camera.name if sc.camera else None)
for c in bpy.data.collections:
    print('COLL', c.name, len(c.objects), 'hide_render', c.hide_render)
for o in bpy.data.objects:
    if o.type in ('LIGHT','CAMERA'):
        print('OBJ', o.type, o.name, tuple(round(v,3) for v in o.location), o.data.energy if o.type=='LIGHT' else '', getattr(o.data,'type',''))
print('LIGHTS',[ (o.name, o.data.type, round(o.data.energy,1)) for o in bpy.data.objects if o.type=='LIGHT'])
cam=sc.camera
print('cam anim', cam.animation_data.action.name if cam.animation_data and cam.animation_data.action else None)
sc.frame_set(1)
print('cam f1', tuple(cam.location), tuple(cam.rotation_euler), cam.data.lens, cam.data.shift_y)
print('world', sc.world.name if sc.world else None)
import mathutils
