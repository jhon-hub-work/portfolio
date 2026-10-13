"""Least-squares camera fit: our world landmarks <-> pixel positions read off v2_master.gif (640x360)."""
import sys, os, math, numpy as np
from scipy.optimize import least_squares
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v2_cfg as C

def layout():
    # right fillers (same loop as v2_books.filler_books)
    x0 = C.GREEN_X0 + C.HERO['Book2_Moving']['t'] + 0.002
    R = []
    for key, t, h in C.FILL_RIGHT:
        if x0 + t > C.X_R - 0.003: break
        R.append((x0 + t / 2, h, t)); x0 += t + 0.0015
    return R
R = layout()
tall = [r for r in R if r[1] > 0.33][0]       # the 0.332 tall tan
blue_x = C.BLUE_X0 + C.HERO['Book1_Code']['t'] / 2
Y = C.SPINE_Y
pts = [  # (world xyz, pixel uv, weight)
    ((C.X_L, C.FRONT_Y + 0.004, 0.0), (258, 262), 1.0),            # far end of the main plank, front-top corner
    ((C.X_L, C.FRONT_Y + 0.004, C.COMP_H), (260, 60), 1.0),       # far end of the upper plank, front-bottom edge
    ((blue_x, Y, 0.0012), (377, 292), 1.5),                         # blue spine foot
    ((blue_x, Y, 0.0012 + C.HERO['Book1_Code']['h']), (377, 83), 1.5),  # blue spine head
    ((tall[0], Y, 0.0012 + tall[1]), (540, 17), 1.5),               # near tall tan, head
]
def project(p, P):
    cx, cy, cz, th, f, vh = p
    th = math.radians(th)
    a = np.array([-math.cos(th), math.sin(th), 0.0]); r = np.array([math.sin(th), math.cos(th), 0.0]); u = np.array([0, 0, 1.0])
    d = np.array(P) - np.array([cx, cy, cz])
    z = d @ a; x = d @ r; y = d @ u
    return np.array([320 + f * x / z, vh - f * y / z])
def resid(p):
    out = []
    for P, uv, w in pts:
        out += list((project(p, P) - np.array(uv)) * w)
    # plank front-top edge passes through (440,325) and (360,295): sample the 3D line
    xs = np.linspace(-0.2, 0.6, 400)
    for uv in ((440, 325), (360, 295)):
        d = min(np.linalg.norm(project(p, (x, C.FRONT_Y + 0.004, 0.0)) - np.array(uv)) for x in xs)
        out.append(d)
    th = math.radians(p[3])
    out.append((320 - p[4] * math.tan(th) - 58) * 0.5)   # vanishing point of the shelf direction (read off the plank / book-base / top-plank lines)
    out.append((p[5] - 168) * 0.5)
    return out
best = None
for th0 in (28, 32, 36):
    for f0 in (700, 900, 1100):
        for cx0 in (0.7, 0.95):
            p0 = [cx0, -0.6, 0.2, th0, f0, 135]
            s = least_squares(resid, p0, bounds=([0.3, -1.2, 0.05, 15, 400, 90], [1.6, -0.25, 0.4, 55, 1800, 190]))
            if best is None or s.cost < best.cost: best = s
p = best.x
print('cam xyz %.3f %.3f %.3f  theta %.2f  f %.0f px (lens %.1f mm @36)  horizon v %.1f (shift_y %.4f)  rms-ish cost %.2f' % (p[0], p[1], p[2], p[3], p[4], p[4] / 640 * 36, p[5], (p[5] - 180) / 640, best.cost))
for P, uv, w in pts:
    print(' ', uv, '->', project(p, P).round(1))
