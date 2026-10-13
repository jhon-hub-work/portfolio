"""Pure-python book specs shared by build_scene (Blender) and make_foil.py (system python + PIL).
Order left to right (master reference): RED leaning (Book3_Untold) - BLUE (Book1_Code) - GREEN (Book2_Moving)."""
import math

BOOKS = {
    'Book1_Code':   dict(title=['CODE', '&', 'AUTOMATION'], mark='code', t=0.068, h=0.297, d=0.205, label_z=0.745, mark_z=0.905,
                         foot='ENGLISH PRESS', bands=[0.045, 0.10, 0.215, 0.60, 0.885]),
    'Book2_Moving': dict(title=['MOVING', 'PICTURES'], mark='play', t=0.060, h=0.285, d=0.200, label_z=0.745, mark_z=0.905,
                         foot='LONDON', bands=[0.045, 0.10, 0.215, 0.60, 0.885]),
    'Book3_Untold': dict(title=None, orient='v', title_v='UNTOLD CHAPTERS', t=0.074, h=0.305, d=0.205, bands=[0.07, 0.25, 0.75, 0.93]),
}
SAG = 0.17  # spine sagitta as a fraction of thickness


def spine_geom(t):
    s = SAG * t
    R = ((t / 2) ** 2 + s * s) / (2 * s)
    a = math.asin((t / 2) / R)
    return dict(sag=s, R=R, half_angle=a, S=2 * R * a)


PX_PER_M = 14000
