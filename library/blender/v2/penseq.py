"""Per-frame hand-vs-books/shelf penetration (exact rounded-spine test), no BVH.   blender -b x.blend -P penseq.py -- [step]"""
import sys, os
HERE=r'D:\Work\Claude\portfolio\library\blender\v2'
sys.path.insert(0,HERE); sys.path.insert(0,os.path.join(HERE,'..'))
import bpy, numpy as np
import v2_collide as C
argv=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
step=int(argv[0]) if argv else 4
sc=bpy.context.scene
worst=(0,0)
for f in list(range(sc.frame_start, sc.frame_end+1, step))+[sc.frame_end]:
    sc.frame_set(f)
    dg=bpy.context.evaluated_depsgraph_get()
    d,k,per=C.penetration(C.hand_points(dg),C.boxes(dg=dg))
    if d*1000>worst[0]: worst=(d*1000,f)
    if d*1000>0.6: print('f%03d %.2f mm %d verts %s'%(f,d*1000,k,{n:(v[0],round(v[1]*1000,1)) for n,v in per.items()}))
print('WORST %.2f mm at f%d'%worst)
