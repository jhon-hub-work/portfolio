"""V2 bookcase: warm satin walnut, 3 compartments (upper / main / lower), thick uprights, dark back panel.
Main compartment inner height COMP_H = 0.40 m: books stay under 0.335 m, so a hand has >= 6.5 cm of headroom."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bpy, math
from mathutils import Vector
from b_common import box_bm, mesh_obj, add_bevel, smart_uv
import v2_cfg as C
from v2_mats import wood_mat, plain_mat

Z_UP_BOT = C.Z_MID_TOP + C.COMP_H                 # underside of the upper plank (0.40)
Z_UP_TOP = Z_UP_BOT + C.PLANK_T                   # 0.44 : floor of the upper compartment
Z_LOW_TOP = C.Z_MID_TOP - C.PLANK_T - C.COMP_H    # -0.44: floor of the lower compartment
Z_LOW_BOT = Z_LOW_TOP - C.PLANK_T
Z_CROWN = Z_UP_TOP + C.COMP_H                     # 0.84 ceiling of the upper compartment
UP_T = 0.040                                      # upright thickness


def build_shelf(coll):
    objs = {}
    wood_up = wood_mat('v2_wood_upright', seed=1, scale=0.9, rot=(0, math.radians(90), 0), value=0.6)
    wood_up_r = wood_mat('v2_wood_upright_r', seed=2, scale=0.9, rot=(0, math.radians(90), 0), value=1.9)
    wood_pl = [wood_mat('v2_wood_plank%d' % i, seed=3 + i, scale=1.0, value=v, rough=(0.22, 0.42)) for i, v in enumerate((2.6, 0.45, 1.6, 1.2))]
    back = wood_mat('v2_wood_back', tint=(0.34, 0.22, 0.14), seed=9, scale=0.8, value=0.025, rough=(0.5, 0.8), coat=0.05)

    def box(name, x0, x1, y0, y1, z0, z1, mat, bevel=0.004):
        bm = box_bm(x1 - x0, y1 - y0, z1 - z0, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        ob = mesh_obj(name, bm, coll, smooth=False)
        ob.data.materials.append(mat)
        if bevel:
            add_bevel(ob, bevel, 3, 35)
        smart_uv(ob)
        objs[name] = ob
        return ob

    xl, xr = C.X_L - UP_T, C.X_R + UP_T
    fy, by = C.FRONT_Y, C.BACK_Y
    ztop, zbot = Z_CROWN + C.PLANK_T, Z_LOW_BOT - 0.06
    box('Upright_L', xl, C.X_L, fy, by, zbot, ztop, wood_up, 0.005)
    box('Upright_R', C.X_R, xr, fy, by, zbot, ztop, wood_up_r, 0.005)
    box('Plank_Mid', C.X_L - 0.002, C.X_R + 0.002, fy + 0.004, by, C.Z_MID_TOP - C.PLANK_T, C.Z_MID_TOP, wood_pl[0], 0.006)
    box('Plank_Up', C.X_L - 0.002, C.X_R + 0.002, fy + 0.004, by, Z_UP_BOT, Z_UP_TOP, wood_pl[1], 0.004)
    box('Plank_Low', C.X_L - 0.002, C.X_R + 0.002, fy + 0.004, by, Z_LOW_BOT, Z_LOW_TOP, wood_pl[2], 0.004)
    box('Plank_Crown', xl, xr, fy - 0.01, by, Z_CROWN, ztop, wood_pl[3], 0.006)
    # dark back panel, one slab with a soft vertical seam texture from the wood
    box('Back', xl, xr, by, by + 0.02, zbot, ztop, back, 0.0)
    return objs
