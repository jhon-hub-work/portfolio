"""hm6_collide.py <frame...> : writes posed hand verts (numpy FK of fit_<fr>_L_hm5.json) to hm5/hv_<fr>.npy (+ tip idx) ; then run  blender -b library_v2.blend -P hm5/inside_books.py -- <fr...>  for the exact mesh test"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit2 as F
HERE = os.path.dirname(os.path.abspath(__file__))
m = F.Model(mirror=True)
for fr in [int(a) for a in sys.argv[1:]]:
    p = json.load(open(os.path.join(HERE, 'fit_%02d_L_hm5.json' % fr)))['p']
    X = m.skin(p)
    np.savez(os.path.join(HERE, '..', 'hm5', 'hv_%02d.npz' % fr), X=X[m.hand_vis], tips=X[m.tip_idx])
