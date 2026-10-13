"""Pattern-search the hook pose so the index tip, thumb tip and wrist land on the master's positions (green book)."""
import sys, os, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ['NOPOSE'] = '1'
import bpy
from mathutils import Vector, Matrix, Euler
from b_common import *
import b_hand
reset_scene()
coll = collection('Hand')
res = b_hand.build_hand(coll)
ao = res['rig']
bones = list(b_hand.POSE.keys())
import numpy as np
CAMP = np.array([-0.75, -1.0, 0.322]); YAW = math.radians(34.0); F = 1895.0; PX, PY = 581.5, 113.0
def pix(P):
    d = np.array(P) - CAMP
    ax = np.array([np.sin(YAW), np.cos(YAW), 0]); rt = np.array([np.cos(YAW), -np.sin(YAW), 0])
    z = d @ ax; x = d @ rt; y = d[2]
    return np.array([PX + F * x / z, PY - F * y / z])
# master pixel targets (1163x715 crop): (bone, 'head'|'tail', pixel)
PT = [('index.03', 'tail', (827, 160)), ('index.02', 'tail', (865, 160)), ('index.01', 'tail', (910, 158)), ('index.01', 'head', (961, 241)),
      ('thumb.03', 'tail', (807, 330)), ('thumb.02', 'tail', (860, 335)), ('hand', 'head', (1042, 357))]
WRIST = Vector((0.30, -0.04, 0.135))
names = ['wx', 'wy', 'wz', 'elev', 'yaw', 'roll', 'hz', 'hx',
         'i1', 'i2', 'i3', 't1x', 't1z', 't2', 't3', 'm1', 'm2', 'm3', 'r1', 'r2', 'r3', 'p1', 'p2', 'p3', 'i1z', 'hy', 'sc']
p0 = dict(wx=0.30, wy=-0.04, wz=0.135, elev=15, yaw=0, roll=-90, hz=20, hx=0, i1=10, i2=40, i3=40, t1x=5, t1z=-10, t2=10, t3=10,
          m1=50, m2=70, m3=40, r1=60, r2=80, r3=45, p1=65, p2=85, p3=45, i1z=-4, hy=0, sc=1.3)

def apply(p):
    e = math.radians(p['elev']); a = math.radians(p['yaw'])
    fd = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), -math.sin(e)))
    ao.matrix_world = b_hand.placement_matrix(Vector((p['wx'], p['wy'], p['wz'])), fd, p['roll'], p['sc'])
    def setb(n, x=0, y=0, z=0):
        pb = ao.pose.bones[n]; pb.rotation_mode = 'XYZ'; pb.rotation_euler = Euler((math.radians(x), math.radians(y), math.radians(z)), 'XYZ')
    setb('hand', p['hx'], p['hy'], p['hz'])
    setb('index.01', p['i1'], 0, p['i1z']); setb('index.02', p['i2']); setb('index.03', p['i3'])
    setb('thumb.01', p['t1x'], 0, p['t1z']); setb('thumb.02', p['t2']); setb('thumb.03', p['t3'])
    for f, k in (('middle', 'm'), ('ring', 'r'), ('pinky', 'p')):
        setb(f + '.01', p[k + '1']); setb(f + '.02', p[k + '2']); setb(f + '.03', p[k + '3'])
    bpy.context.view_layer.update()

def tip(n):
    return ao.matrix_world @ ao.pose.bones[n].tail
def bp_(n, w):
    pb = ao.pose.bones[n]
    return ao.matrix_world @ (pb.tail if w == 'tail' else pb.head)

def cost(p):
    apply(p)
    c = 0.0
    for n, w, t in PT:
        P = bp_(n, w)
        c += 0.02 * float(np.sum((pix(P) - np.array(t)) ** 2))
    for n in ('index.03', 'thumb.03', 'middle.03'):
        y = tip(n).y
        if y > 0.0: c += 4000 * y ** 2
        if y < -0.045: c += 4000 * (y + 0.045) ** 2
    for n in ('ring.03', 'pinky.03', 'ring.02', 'pinky.02'):
        if tip(n).y > 0.0: c += 2000 * tip(n).y ** 2
    # thumb should stay long and straight-ish like the master
    c += 0.05 * (p['t1x'] ** 2 + p['t2'] ** 2 + p['t3'] ** 2) * 0.1
    for k, v in p.items():
        c += 2e-5 * (v - p0[k]) ** 2 * (1 if k not in ('wx', 'wy', 'wz', 'sc') else 0.0)
    return c

best = dict(p0); bc = cost(best)
random.seed(3)
step = {k: (0.01 if k in ('wx', 'wy', 'wz') else (0.05 if k == 'sc' else 6.0)) for k in names}
for it in range(9000):
    k = random.choice(names)
    q = dict(best); q[k] += random.gauss(0, step[k])
    lim = {'i1': (0, 45), 'i2': (0, 90), 'i3': (0, 70), 'm1': (0, 90), 'm2': (0, 100), 'm3': (0, 80), 'r1': (0, 90), 'r2': (0, 100), 'r3': (0, 80),
           'p1': (0, 90), 'p2': (0, 100), 'p3': (0, 80), 't1x': (-10, 70), 't1z': (-45, 20), 't2': (-10, 50), 't3': (-10, 50),
           'hz': (0, 45), 'hx': (-45, 30), 'hy': (-12, 12), 'i1z': (-15, 15), 'elev': (0, 40), 'sc': (1.1, 1.8), 'yaw': (-25, 25), 'roll': (-120, -60)}
    if k in lim: q[k] = max(lim[k][0], min(lim[k][1], q[k]))
    c = cost(q)
    if c < bc:
        best, bc = q, c
    if it % 700 == 699:
        for k2 in step: step[k2] *= 0.7
apply(best)
print("FIT cost", bc)
for n, w, t in PT: print("FIT px", n, w, [round(float(x)) for x in pix(bp_(n, w))], t)
print("FIT params", {k: round(v, 3) for k, v in best.items()})
