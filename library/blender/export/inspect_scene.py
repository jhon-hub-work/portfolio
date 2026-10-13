import bpy
print("=== OBJECTS")
for o in sorted(bpy.data.objects, key=lambda o: (o.type, o.name)):
    n = ''
    if o.type == 'MESH':
        me = o.data
        n = 'v=%d f=%d uv=%s mats=%s mods=%s' % (len(me.vertices), len(me.polygons), [u.name for u in me.uv_layers], [m.name if m else None for m in me.materials], [m.type for m in o.modifiers])
    print(o.type, o.name, 'parent=%s' % (o.parent.name if o.parent else None), 'coll=%s' % [c.name for c in o.users_collection], n, 'anim=%s' % (o.animation_data.action.name if o.animation_data and o.animation_data.action else None), 'cons=%s' % [c.type for c in o.constraints])
sc = bpy.context.scene
print('frames', sc.frame_start, sc.frame_end, sc.render.fps)
print('actions', [a.name for a in bpy.data.actions])
print('materials', len(bpy.data.materials))
cam = sc.camera
print('CAM', cam.location, cam.rotation_euler, cam.data.lens, cam.data.sensor_width, cam.data.sensor_fit, cam.data.shift_y, sc.render.resolution_x, sc.render.resolution_y)
