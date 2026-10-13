"""Grade the rendered drift frames and encode renders/v2_drift.mp4 (check the dye-busy lock via ffg.sh).
 D:/Work/Claude/.venvs/sci/Scripts/python.exe make_clip.py [frames_dir] [out.mp4]"""
import sys, os, glob, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import grade_v2 as G
R = os.path.abspath(os.path.join(HERE, '..', '..', 'renders'))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(R, '_v2_frames', 'clip')
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(R, 'v2_drift.mp4')
gdir = src + '_graded'
os.makedirs(gdir, exist_ok=True)
files = sorted(glob.glob(os.path.join(src, 'f_*.png')))
print(len(files), 'frames')
for i, f in enumerate(files):
    o = os.path.join(gdir, os.path.basename(f).replace('.png', '.jpg'))
    if os.path.exists(o): continue
    if os.path.getsize(f) < 50000: continue          # placeholder / frame still being written
    try:
        G.save_jpg(G.grade(G.load(f), seed=i + 1), o, q=96)
    except Exception as e:
        print('skip', f, e)
import shutil, time
FF = shutil.which('ffmpeg') or glob.glob(os.path.expanduser('~/AppData/Local/Microsoft/WinGet/Packages/Gyan.FFmpeg*/ffmpeg-*/bin/ffmpeg.exe'))[0]
LOCK = r'D:\Work\Claude\.locks\dye-busy'
while os.path.exists(LOCK) and time.time() - os.path.getmtime(LOCK) < 60:       # DYE first: wait while the lock was touched < 60 s ago
    print('dye-busy active, waiting...'); time.sleep(10)
cmd = [FF, '-y', '-v', 'error', '-framerate', '24', '-i', os.path.join(gdir, 'f_%04d.jpg'),
       '-c:v', 'libx264', '-preset', 'slow', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out]
print(' '.join(cmd))
subprocess.run(cmd, check=True)
print('encoded', out, os.path.getsize(out) // 1024, 'KB')
