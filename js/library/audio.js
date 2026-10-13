// Sound for the library: music (mp3, low), a synthesised fire crackle, woosh, thud and paper.
// Everything starts on the "Enter" click (browser autoplay rule). All synthesis is WebAudio, no extra downloads.
const MUSIC_SRC = 'assets/library/music.mp3';
const MUSIC_LEVEL = 0.2;

let ctx = null, master = null, musicGain = null, fireGain = null, noiseBuf = null;
let musicEl = null, muted = false, started = false, fireTimer = 0, ducked = false;
const listeners = new Set();

try { muted = localStorage.getItem('lib-muted') === '1'; } catch (e) {}

function makeNoise(seconds, brown) {
  const n = Math.floor(ctx.sampleRate * seconds), b = ctx.createBuffer(1, n, ctx.sampleRate), d = b.getChannelData(0);
  let last = 0;
  for (let i = 0; i < n; i++) {
    const w = Math.random() * 2 - 1;
    if (brown) { last = (last + 0.02 * w) / 1.02; d[i] = last * 3.5; } else d[i] = w;
  }
  return b;
}
function burst({ dur = 0.2, type = 'bandpass', f0 = 1000, f1 = f0, q = 1, gain = 0.2, attack = 0.01, delay = 0, out = master }) {
  if (!ctx) return;
  const t = ctx.currentTime + delay;
  const src = ctx.createBufferSource(); src.buffer = noiseBuf; src.loop = true;
  src.playbackRate.value = 0.8 + Math.random() * 0.4;
  const f = ctx.createBiquadFilter(); f.type = type; f.Q.value = q;
  f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(Math.max(20, f1), t + dur);
  const g = ctx.createGain();
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  src.connect(f); f.connect(g); g.connect(out);
  src.start(t, Math.random() * 1.5); src.stop(t + dur + 0.05);
}

function crackleLoop() {
  // rumble is a continuous bed; pops are scheduled at random
  const pops = 1 + Math.floor(Math.random() * 3);
  for (let i = 0; i < pops; i++) {
    burst({ dur: 0.012 + Math.random() * 0.03, type: 'bandpass', f0: 1800 + Math.random() * 4500, f1: 900, q: 2 + Math.random() * 4, gain: 0.15 + Math.random() * 0.55, attack: 0.002, delay: Math.random() * 0.25, out: fireGain });
  }
  fireTimer = setTimeout(crackleLoop, 90 + Math.random() * 420);
}

export function startAudio() {
  if (started) { ctx && ctx.state === 'suspended' && ctx.resume(); return; }
  started = true;
  const AC = window.AudioContext || window.webkitAudioContext;
  if (!AC) return;
  ctx = new AC();
  master = ctx.createGain(); master.gain.value = muted ? 0 : 1; master.connect(ctx.destination);
  noiseBuf = makeNoise(3, false);

  // music: an <audio> element keeps streaming light, a media source routes it through the master
  musicEl = new Audio(MUSIC_SRC); musicEl.loop = true; musicEl.preload = 'auto';
  musicGain = ctx.createGain(); musicGain.gain.value = 0;
  try { ctx.createMediaElementSource(musicEl).connect(musicGain); musicGain.connect(master); } catch (e) {}
  musicEl.play().then(() => musicGain.gain.linearRampToValueAtTime(MUSIC_LEVEL, ctx.currentTime + 3.5)).catch(() => {});

  // fire: a brown-noise rumble with a slow swell, plus random pops
  fireGain = ctx.createGain(); fireGain.gain.value = 0; fireGain.connect(master);
  const rumble = ctx.createBufferSource(); rumble.buffer = makeNoise(4, true); rumble.loop = true;
  const lp = ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 420;
  const rg = ctx.createGain(); rg.gain.value = 0.55;
  rumble.connect(lp); lp.connect(rg); rg.connect(fireGain); rumble.start();
  const hiss = ctx.createBufferSource(); hiss.buffer = noiseBuf; hiss.loop = true;
  const hp = ctx.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 3200;
  const hg = ctx.createGain(); hg.gain.value = 0.018;
  hiss.connect(hp); hp.connect(hg); hg.connect(fireGain); hiss.start();
  fireGain.gain.linearRampToValueAtTime(0.5, ctx.currentTime + 2.5);
  crackleLoop();
  document.addEventListener('visibilitychange', () => {
    if (!ctx) return;
    if (document.hidden) ctx.suspend(); else if (!muted) ctx.resume();
  });
}

export const woosh = () => burst({ dur: 0.55, f0: 350, f1: 2600, q: 0.9, gain: 0.5, attack: 0.18 }) || burst({ dur: 0.45, f0: 2600, f1: 500, q: 0.8, gain: 0.35, attack: 0.05, delay: 0.3 });
export function thud() {
  if (!ctx) return;
  const t = ctx.currentTime;
  const o = ctx.createOscillator(), g = ctx.createGain();
  o.type = 'sine'; o.frequency.setValueAtTime(140, t); o.frequency.exponentialRampToValueAtTime(42, t + 0.22);
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.9, t + 0.012); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.34);
  o.connect(g); g.connect(master); o.start(t); o.stop(t + 0.4);
  burst({ dur: 0.1, type: 'lowpass', f0: 900, f1: 200, q: 0.7, gain: 0.5, attack: 0.004 });
}
export const paper = (speed = 1) => burst({ dur: 0.18 + 0.2 / Math.max(0.6, speed), f0: 2400 + Math.random() * 1400, f1: 5200, q: 0.7, gain: Math.min(0.16, 0.05 + 0.05 * speed), attack: 0.03 });
export const tick = () => burst({ dur: 0.05, f0: 1200, f1: 700, q: 3, gain: 0.08, attack: 0.004 });

export function setMuted(m) {
  muted = !!m;
  try { localStorage.setItem('lib-muted', muted ? '1' : '0'); } catch (e) {}
  if (ctx) { master.gain.cancelScheduledValues(ctx.currentTime); master.gain.linearRampToValueAtTime(muted ? 0 : 1, ctx.currentTime + 0.25); if (!muted && ctx.state === 'suspended') ctx.resume(); }
  listeners.forEach(f => f(muted));
}
export const isMuted = () => muted;
export const onMute = f => listeners.add(f);
export function duck(on) {                         // music goes quiet while a reel plays with sound
  if (!ctx || ducked === on) return; ducked = on;
  musicGain.gain.cancelScheduledValues(ctx.currentTime);
  musicGain.gain.linearRampToValueAtTime(on ? 0.03 : MUSIC_LEVEL, ctx.currentTime + 0.6);
}
export const ready = () => started;
