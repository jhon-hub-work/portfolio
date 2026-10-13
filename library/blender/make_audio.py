"""Audio for preview_grab.mp4: calm piano bed + synthesized fire crackle + synthesized woosh on the pull.
Run with the sci venv (numpy + scipy):  D:/Work/Claude/.venvs/sci/Scripts/python.exe make_audio.py
Output: renders/frames/audio.wav (44.1 kHz stereo). The woosh is timed to the pull (frames 113-151 @ 24 fps)."""
import subprocess, numpy as np, os, sys
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, lfilter

SR = 44100
FPS = 24
MODE = sys.argv[1] if len(sys.argv) > 1 else 'green'
DUR = (204 if MODE == 'green' else 228) / FPS
ROOT = r"D:\Work\Claude\portfolio\library"
MUSIC = r"D:\Work\Claude\videos\_publish\music\2a901f59596053ad.mp3"      # Calm Piano - leberch (Pixabay licence)
OUT = os.path.join(ROOT, "renders", "frames", "audio_%s.wav" % MODE)
rng = np.random.default_rng(7)
N = int(SR * DUR)
t = np.arange(N) / SR


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, hi], btype='band', fs=SR, output='sos'), x)


def lp(x, f, order=2):
    return sosfilt(butter(order, f, btype='low', fs=SR, output='sos'), x)


# ---- music bed (start 14 s into the track, low, fades in/out)
CACHE = os.path.join(ROOT, 'renders', 'frames', 'music_cache.npy')
if os.path.exists(CACHE):
    music = np.load(CACHE)
else:
    music = None
raw = None if music is not None else subprocess.run(['ffmpeg', '-v', 'error', '-ss', '14', '-t', str(DUR), '-i', MUSIC, '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'],
                     capture_output=True, check=True).stdout
if raw is not None:
    music = np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)[:N].copy()
    np.save(CACHE, music)
music = music[:N].copy()
if len(music) < N:
    music = np.vstack([music, np.zeros((N - len(music), 2), np.float32)])
music *= 0.075 / (np.sqrt((music ** 2).mean()) + 1e-9)               # about -22 dBFS RMS
fade = np.minimum(1, t / 1.2) * np.minimum(1, (DUR - t) / 1.8)
music *= fade[:, None]

# ---- fire: low rumble + airy hiss + random pops/crackles
rumble = lp(rng.standard_normal(N), 140) * 0.55
hiss = bp(rng.standard_normal(N), 1500, 6500) * (0.12 + 0.10 * lp(rng.standard_normal(N), 3)[:] * 40)
fire = np.stack([rumble + hiss, rumble + np.roll(hiss, 311)], axis=1) * 0.05
pops = np.zeros((N, 2))
for _ in range(int(DUR * 11)):
    t0 = rng.uniform(0, DUR - 0.1)
    n = int(SR * rng.uniform(0.004, 0.04))
    burst = bp(rng.standard_normal(n), rng.uniform(700, 2500), rng.uniform(3500, 9000)) * np.exp(-np.arange(n) / (n * rng.uniform(0.15, 0.4)))
    amp = rng.exponential(0.07) + 0.01
    pan = rng.uniform(0.25, 0.75)
    i = int(t0 * SR)
    pops[i:i + n, 0] += burst * amp * (1 - pan)
    pops[i:i + n, 1] += burst * amp * pan
fire = (fire + pops) * 3.2

# ---- woosh on the pull (book slides out, frames ~113-151 => 4.67-6.25 s)
w0, wd = 4.62, 1.25
nw = int(SR * wd)
tw = np.arange(nw) / SR
noise = rng.standard_normal(nw)
env = np.sin(np.pi * np.clip(tw / wd, 0, 1)) ** 2.2 * np.exp(-0.5 * ((tw - 0.50) / 0.30) ** 2) ** 0.5
fc = 350 + 2600 * np.sin(np.pi * np.clip(tw / wd, 0, 1)) ** 1.4            # sweep up then down
out = np.zeros(nw); lowp = np.zeros(nw)
z1 = z2 = 0.0
for i in range(nw):                                                       # state-variable band-pass, moving centre
    f = 2 * np.sin(np.pi * fc[i] / SR)
    q = 0.55
    hp = noise[i] - z2 - q * z1
    z1 += f * hp
    z2 += f * z1
    out[i] = z1
woosh = out * env
woosh /= (np.abs(woosh).max() + 1e-9)
woosh = woosh * 0.30 + lp(rng.standard_normal(nw), 900) * env * 0.06
pan = np.linspace(0.35, 0.8, nw)                                           # drifts toward the right with the book
wo = np.zeros((N, 2))
i0 = int(w0 * SR)
wo[i0:i0 + nw, 0] = woosh * (1 - pan)
wo[i0:i0 + nw, 1] = woosh * pan

# ---- soft thud + dust hush when the red book lands on green (blue animation only), frame 150 @ 24 fps
th = np.zeros((N, 2))
if MODE == 'blue':
    t0 = 150 / FPS
    nt = int(SR * 0.6); tt = np.arange(nt) / SR
    body = np.sin(2 * np.pi * (74 * np.exp(-tt * 7.0) + 38) * tt) * np.exp(-tt * 9.0)
    knock = lp(rng.standard_normal(nt), 700) * np.exp(-tt * 28.0) * 0.8
    hush = bp(rng.standard_normal(nt), 900, 3200) * np.exp(-((tt - 0.12) / 0.16) ** 2) * 0.10
    thud = (body * 0.55 + knock * 0.35 + hush)
    i0 = int(t0 * SR)
    th[i0:i0 + nt, 0] = thud * 0.55; th[i0:i0 + nt, 1] = thud * 0.45
    # a tiny second settle tap
    t1 = 0.22
    i1 = int((t0 + t1) * SR); n1 = int(SR * 0.2); t1a = np.arange(n1) / SR
    tap = np.sin(2 * np.pi * 55 * t1a) * np.exp(-t1a * 16) * 0.12
    th[i1:i1 + n1, 0] += tap; th[i1:i1 + n1, 1] += tap
mix = music + fire + wo + th
mix *= 0.9 / max(1e-9, np.abs(mix).max())
wavfile.write(OUT, SR, (mix * 32767).astype(np.int16))
print("audio written", OUT, "rms music %.3f fire %.3f woosh peak %.2f" % (np.sqrt((music ** 2).mean()), np.sqrt((fire ** 2).mean()), np.abs(wo).max()))
