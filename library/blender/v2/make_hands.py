"""Grade rendered hand frames (grade_v2.py) and encode mp4 (waits on the dye-busy lock before ffmpeg).

  D:/Work/Claude/.venvs/sci/Scripts/python.exe make_hands.py <frames_dir> <out.mp4> [--keep]
  D:/Work/Claude/.venvs/sci/Scripts/python.exe make_hands.py --concat out_all.mp4 a.mp4 b.mp4 ...
Frames: <frames_dir>/f_%04d.png (16-bit raw from render_hands.py) -> <frames_dir>_graded/f_%04d.jpg -> mp4 24 fps."""
import sys, os, glob, subprocess, shutil, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
FF = shutil.which('ffmpeg') or glob.glob(os.path.expanduser('~/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe'))[0]
LOCK = r'D:\Work\Claude\.locks\dye-busy'


def wait_lock():
    while os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) < 60:       # DYE first
        print('dye-busy active, waiting...', flush=True); time.sleep(10)


def run_ff(cmd):
    wait_lock()
    subprocess.run(cmd, check=True)


if sys.argv[1] == '--concat':
    out, ins = sys.argv[2], sys.argv[3:]
    lst = out + '.txt'
    open(lst, 'w').write(''.join("file '%s'\n" % i.replace('\\', '/') for i in ins))
    run_ff([FF, '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', '-movflags', '+faststart', out])
    os.remove(lst)
    print('concat ->', out, os.path.getsize(out) // 1024, 'KB')
    sys.exit(0)

import grade_v2 as G
src, out = sys.argv[1], sys.argv[2]
gdir = src.rstrip('\\/') + '_graded'
os.makedirs(gdir, exist_ok=True)
files = sorted(glob.glob(os.path.join(src, 'f_*.png')))
print(len(files), 'frames')
for i, f in enumerate(files):
    o = os.path.join(gdir, os.path.basename(f).replace('.png', '.jpg'))
    if os.path.exists(o):
        continue
    G.save_jpg(G.grade(G.load(f), seed=i + 1), o, q=96)
run_ff([FF, '-y', '-v', 'error', '-framerate', '24', '-i', os.path.join(gdir, 'f_%04d.jpg'),
        '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out])
print('encoded', out, os.path.getsize(out) // 1024, 'KB')
