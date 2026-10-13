"""V2 books. Heroes reuse b_books.make_book (leather + raised bands + FoilUV gold foil); the filler books reuse
b_books.make_shell with the lighter v2 cloth material (and no page block: nothing of it is ever visible)."""
import sys, os, math, random
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import bpy
from mathutils import Vector
import b_books
import v2_cfg as C
from v2_mats import filler_mat
import v2_shelf as S

VARIANTS = ['A', 'C', 'B', 'E', 'D']
RELIEF = 0.45     # the GIF's bands are subtle: scale the (v1) raised-band relief down
_bump = b_books.bump
b_books.bump = lambda z, centers, hw=0.0045: RELIEF * _bump(z, centers, hw)


def hero_books(coll):
    out = {}
    for nm, sp in C.HERO.items():
        foil = os.path.join(C.FOIL_DIR, nm + '.png')
        sh, pg = b_books.make_book(nm, sp['t'], sp['h'], sp['d'], sp['bands'], coll, sp['base'], sp['wear'], sp['seed'],
                                   foil, True, 0.7)
        out[nm] = sh
    b1, b2, b3 = out['Book1_Code'], out['Book2_Moving'], out['Book3_Untold']
    b1.location = (C.BLUE_X0 + C.HERO['Book1_Code']['t'] / 2, C.BLUE_Y, 0.0012)
    b2.location = (C.GREEN_X0 + C.HERO['Book2_Moving']['t'] / 2, C.GREEN_Y, 0.0012)
    b3.rotation_euler = (0.0, math.radians(C.RED_LEAN), 0.0)
    R = b3.rotation_euler.to_matrix()
    pts = [R @ v.co for v in b3.data.vertices]
    max_x = max(p.x for p in pts); min_z = min(p.z for p in pts); min_x = min(p.x for p in pts)
    b3.location = Vector((C.BLUE_X0 - 0.0010 - max_x, C.RED_Y, 0.0010 - min_z))
    out['_red_min_x'] = b3.location.x + min_x
    return out


def _soften(rgb, sat=0.95, val=0.93):
    l = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    return tuple(max(0, min(255, int((l + (v - l) * sat) * val))) for v in rgb)


def filler(name, key, t, h, xc, y, z0, coll, i, bands_var=None, tilt=0.0, lying=False):
    var = bands_var or VARIANTS[i % len(VARIANTS)]
    bands = C.FILL_VARIANTS[var]['bands']
    base, wear = (_soften(C.PAL[key][0]), _soften(C.PAL[key][1]))
    rnd = random.Random(100 + i)
    d = 0.185 + rnd.uniform(0, 0.02)
    sh = b_books.make_shell(name, t, h, d, bands, coll, seed=i)
    mask = os.path.join(C.FOIL_DIR, 'fill_%s.png' % var)
    sh.data.materials.append(filler_mat(name + '_mat', base, wear, mask, seed=i, h=h))
    if lying:
        sh.rotation_euler = (0, math.radians(90), 0)
        sh.location = (xc, y, z0 + t / 2 + 0.0012)
    else:
        sh.rotation_euler = (0, math.radians(tilt), 0)
        sh.location = (xc, y, z0 + 0.0012)
    return sh


def filler_books(coll, red_min_x):
    out = []
    rnd = random.Random(5)
    i = 0
    # --- left of the heroes: packed leftwards from the red book to the far upright
    x1 = red_min_x - 0.002
    for key, t, h in C.FILL_LEFT:
        x0 = x1 - t
        if x0 < C.X_L + 0.004:
            break
        out.append(filler('FillL_%d' % i, key, t, h, x0 + t / 2, C.SPINE_Y + rnd.uniform(-0.003, 0.004), 0.0, coll, i))
        x1 = x0 - 0.0015
        i += 1
    # --- right of the heroes, packed rightwards to the near upright
    x0 = C.GREEN_X0 + C.HERO['Book2_Moving']['t'] + 0.002
    for key, t, h in C.FILL_RIGHT:
        if x0 + t > C.X_R - 0.003:
            break
        out.append(filler('FillR_%d' % i, key, t, h, x0 + t / 2, C.SPINE_Y + rnd.uniform(-0.002, 0.004), 0.0, coll, i))
        x0 += t + 0.0015
        i += 1
    return out, i


def other_shelves(coll, start_i):
    """Upper and lower compartments: fewer books, mostly in shadow (partly visible at the frame edges)."""
    out = []
    rnd = random.Random(21)
    keys = list(C.PAL.keys())
    i = start_i
    # upper: standing row from the far end
    x = C.X_L + 0.006
    while x < C.X_L + 0.40:
        t = rnd.uniform(0.022, 0.044); h = rnd.uniform(0.25, 0.34)
        out.append(filler('Up_%d' % i, rnd.choice(keys), t, h, x + t / 2, C.SPINE_Y + rnd.uniform(-0.003, 0.006), S.Z_UP_TOP, coll, i))
        x += t + 0.0015; i += 1
    # lower: a standing row from the far end (its tops show at the bottom-left of the frame), then a flat stack on the right
    x = C.X_L + 0.006
    while x < C.X_L + 0.34:
        t = rnd.uniform(0.024, 0.046); h = rnd.uniform(0.27, 0.35)
        out.append(filler('Low_%d' % i, rnd.choice(keys), t, h, x + t / 2, C.SPINE_Y + rnd.uniform(-0.003, 0.006), S.Z_LOW_TOP, coll, i))
        x += t + 0.0015; i += 1
    z = S.Z_LOW_TOP
    for k, (key, t, L) in enumerate((('brown', 0.036, 0.26), ('sage2', 0.030, 0.24), ('tan2', 0.034, 0.25))):
        out.append(filler('Low_flat_%d' % k, key, t, 0.0 + L, C.X_L + 0.40 + rnd.uniform(0, 0.01), C.SPINE_Y + 0.006, z, coll, i, lying=True))
        z += t + 0.0015; i += 1
    return out
