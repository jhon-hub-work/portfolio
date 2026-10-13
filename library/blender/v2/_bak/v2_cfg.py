"""V2 lookdev constants (pure python, importable by Blender and by system python).

World frame = the old library frame so the hand rig / old physics numbers stay meaningful:
x along the shelf, y into the shelf (spines face -y, spine apex plane y ~ 0.012), z up, main shelf plank top z = 0.
The V2 camera sits on the +x side and looks toward -x (shelf recedes to the LEFT of the frame, as in v2_master.gif).
"""
import math, os

V2 = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(V2, '..', '..'))
BLENDER = os.path.join(ROOT, 'blender')
RENDERS = os.path.join(ROOT, 'renders')
FOIL_DIR = os.path.join(V2, 'foil')

# ---------------------------------------------------------------- camera (fitted to the GIF, see PROGRESS.txt)
CAM = dict(
    loc=(0.732, -0.512, 0.178),   # fitted with fit_cam.py to landmarks read off the GIF (see PROGRESS.txt)
    theta=32.65,                # deg between the shelf direction and the optical axis (axis turned toward the shelf)
    lens=33.3,                 # mm on a 36 mm sensor (f = 592 px at 640 wide): the GIF has strong perspective
    shift_y=-0.0192,            # horizon at v = 168 of 360 (verticals stay vertical)
    fstop=1.8,
    focus=(0.060, 0.012, 0.16),  # blue book spine centre -> sharp zone
)

# ---------------------------------------------------------------- shelf (inner compartment, metres)
X_L, X_R = -0.215, 0.405      # inner faces of the far (left) and near (right) uprights
Z_MID_TOP = 0.0               # main plank top
PLANK_T = 0.040
COMP_H = 0.38                 # inner height of every compartment (tallest book 0.335 -> 4.5 cm headroom, heroes 8+ cm)
FRONT_Y, BACK_Y = -0.050, 0.310
SPINE_Y = 0.012               # spine apex plane of the filler row

# ---------------------------------------------------------------- hero books (slimmer than v1, titles run along the spine)
HERO = {
    'Book1_Code':   dict(title='CODE & AUTOMATION', mark='code', t=0.058, h=0.297, d=0.205, bands=[0.06, 0.12, 0.88, 0.94],
                         base=(46, 66, 98), wear=(96, 112, 140), seed=1),
    'Book2_Moving': dict(title='MOVING PICTURES', mark='play', t=0.052, h=0.285, d=0.200, bands=[0.06, 0.12, 0.88, 0.94],
                         base=(48, 80, 58), wear=(100, 122, 96), seed=2),
    'Book3_Untold': dict(title='UNTOLD CHAPTERS', mark=None, t=0.064, h=0.305, d=0.205, bands=[0.06, 0.12, 0.88, 0.94],
                         base=(100, 44, 44), wear=(150, 104, 98), seed=3),
}
BLUE_X0 = 0.030
GREEN_X0 = BLUE_X0 + HERO['Book1_Code']['t'] + 0.020
BLUE_Y = GREEN_Y = 0.012
RED_Y = 0.024
RED_LEAN = 9.0    # deg, leans right onto blue (the GIF's leaning book is ~6 deg; 20 deg ate 15 cm of shelf)

# ---------------------------------------------------------------- filler palette (sampled from the GIF, then graded warm in post)
PAL = {
    'blue':  ((64, 80, 108), (106, 122, 146)),
    'blue2': ((54, 70, 96), (94, 110, 134)),
    'tan':   ((120, 74, 42), (170, 128, 88)),
    'tan2':  ((108, 66, 38), (158, 116, 78)),
    'tan3':  ((132, 88, 52), (180, 138, 96)),
    'brown': ((78, 46, 30), (128, 88, 62)),
    'brown2': ((90, 54, 34), (138, 98, 70)),
    'sage':  ((74, 88, 66), (116, 130, 100)),
    'sage2': ((64, 78, 60), (106, 120, 92)),
    'grey':  ((104, 90, 72), (150, 136, 112)),
    'brick': ((104, 56, 40), (152, 102, 78)),
}
# left of the heroes (far end first = leftmost in frame): (colour, thickness, height)
FILL_LEFT = [  # listed from the hero side going away (right -> left in the frame)
    ('sage2', 0.026, 0.285), ('sage', 0.022, 0.296), ('tan2', 0.026, 0.292), ('tan3', 0.020, 0.275),
    ('brick', 0.024, 0.284), ('tan', 0.026, 0.272), ('brown', 0.022, 0.262), ('blue2', 0.024, 0.268),
]
# right of the heroes (near the camera): left -> right in the frame
FILL_RIGHT = [
    ('tan', 0.034, 0.304), ('tan2', 0.030, 0.318), ('brown2', 0.028, 0.290), ('blue', 0.030, 0.300),
    ('grey', 0.022, 0.262), ('tan', 0.052, 0.332), ('sage', 0.036, 0.300),
]

# gold band layouts (fractions of the book height) for the filler books; used for the raised bands AND the foil mask
FILL_VARIANTS = {
    'A': dict(bands=[0.07, 0.16, 0.28, 0.58, 0.86], label=(0.31, 0.56), dashes=2),
    'B': dict(bands=[0.09, 0.19, 0.30, 0.74, 0.90], label=(0.34, 0.70), dashes=3),
    'C': dict(bands=[0.05, 0.12, 0.88, 0.95], label=(0.40, 0.72), dashes=2),
    'D': dict(bands=[0.10, 0.22, 0.52, 0.84, 0.92], label=(0.25, 0.49), dashes=2),
    'E': dict(bands=[0.12, 0.20, 0.70, 0.83], label=(0.30, 0.66), dashes=3),
}
