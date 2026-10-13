"""Fire loop assembly (system python): crossfades work/fire_frames into a seamless loop, writes fire_light.json and encodes
fire_loop.webm (VP9) + fire_loop.mp4 (H.264), full range so black is true black for additive blending.
ffmpeg always goes through blender\\fire_ffmpeg.sh (waits while D:\\Work\\Claude\\.locks\\dye-busy is fresh).

  python fire_loop_make.py [--crf-vp9 34] [--crf-h264 26]
"""
import os, sys, json, subprocess, argparse, shutil
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'work')
OUT = r'D:\Work\Claude\portfolio\assets\library'
GATE = '/d/Work/Claude/portfolio/library/blender/fire_ffmpeg.sh'
ap = argparse.ArgumentParser()
ap.add_argument('--crf-vp9', type=int, default=22)
ap.add_argument('--crf-h264', type=int, default=18)
ap.add_argument('--fps', type=int, default=24)
ap.add_argument('--gain', type=float, default=0.55)   # display-space additive over the already-lit hearth overshoots: 0.5 fits the Cycles poster best
a = ap.parse_args()

crop = json.load(open(os.path.join(WORK, 'fire_crop.json')))
f0, N, X = crop['f0'], crop['n'], crop['x']
src = [np.asarray(Image.open(os.path.join(WORK, 'fire_frames', 'f%04d.png' % (f0 + i))).convert('RGB'), np.float32) for i in range(N + X)]
H, W = src[0].shape[:2]
out = []
for i in range(N):
    if i < X:
        w = i / X                       # o[0] = s[N] (continues the sequence after o[N-1] = s[N-1]); o[X] = s[X]
        fr = (1 - w) * src[N + i] + w * src[i]
    else:
        fr = src[i]
    out.append(fr)
fd = os.path.join(WORK, 'fire_loop_frames')
shutil.rmtree(fd, ignore_errors=True); os.makedirs(fd)
lum = []
for i, fr in enumerate(out):
    im = np.clip(fr * a.gain + 0.5, 0, 255).astype(np.uint8)
    Image.fromarray(im).save(os.path.join(fd, '%03d.png' % i))
    lum.append(float((0.2126 * fr[..., 0] + 0.7152 * fr[..., 1] + 0.0722 * fr[..., 2]).mean()))
lum = np.array(lum)
norm = (lum - lum.min()) / max(lum.max() - lum.min(), 1e-9)
# loop-seam check: distance between o[N-1] and o[0] vs a typical neighbour step
step = np.mean([np.abs(out[i + 1] - out[i]).mean() for i in range(N - 1)])
seam = np.abs(out[0] - out[-1]).mean()
print('FIRELOOP frames %d (%dx%d), seam diff %.2f vs typical step %.2f (0-255 scale)' % (N, W, H, seam, step))
os.makedirs(OUT, exist_ok=True)
json.dump(dict(fps=a.fps, frames=N, duration=round(N / a.fps, 4), brightness=[round(float(v), 4) for v in norm],
               mean_luma_range=[round(float(lum.min()), 3), round(float(lum.max()), 3)],
               note='brightness[i] = normalised 0..1 mean luma of loop frame i (frame i plays at t = i / fps); drive the FireAnchor point light intensity with it'),
          open(os.path.join(OUT, 'fire_light.json'), 'w'))


def ff(args):
    cmd = ['C:/Program Files/Git/bin/bash.exe', GATE] + args
    print('FFMPEG', ' '.join(args[:6]), '...')
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-1500:]); sys.exit(1)


inp = ['-y', '-framerate', str(a.fps), '-i', os.path.join(fd, '%03d.png').replace('\\', '/')]
ff(inp + ['-c:v', 'libvpx-vp9', '-crf', str(a.crf_vp9), '-b:v', '0', '-row-mt', '1', '-deadline', 'good', '-cpu-used', '1',
          '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2:0:0:black,scale=in_range=full:out_range=full,format=yuv420p', '-color_range', 'pc', '-an', os.path.join(OUT, 'fire_loop.webm').replace('\\', '/')])
ff(inp + ['-c:v', 'libx264', '-preset', 'slow', '-crf', str(a.crf_h264), '-profile:v', 'high',
          '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2:0:0:black,scale=in_range=full:out_range=full,format=yuv420p', '-color_range', 'pc', '-movflags', '+faststart', '-an',
          os.path.join(OUT, 'fire_loop.mp4').replace('\\', '/')])
for n in ('fire_loop.webm', 'fire_loop.mp4', 'fire_light.json'):
    print('FIRELOOP', n, os.path.getsize(os.path.join(OUT, n)), 'bytes')
