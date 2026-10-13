// Library front page: capability check, poster first paint, Enter (sound + 3D download), 3D or 2D books.
import * as sound from './audio.js';

const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const base = (params.get('assets') || 'assets/library/').replace(/([^/])$/, '$1/');
const PAGES = 'assets/library/pages/';
if (params.get('assets')) {                       // dev only: point the poster at another asset folder
  const pic = document.getElementById('poster');
  pic.querySelector('source').srcset = base + 'poster_mobile.webp'; pic.querySelector('img').src = base + 'poster.webp';
}
const body = document.body;
const TITLES = { blue: 'Code & Automation', green: 'Moving Pictures', red: 'Untold Chapters' };
const DATA = { blue: 'code', green: 'moving', red: 'untold' };
const ORDER = ['red', 'blue', 'green'];        // left to right on the shelf

// ---------------------------------------------------------------- capability
const small = matchMedia('(max-width: 768px), (max-aspect-ratio: 1/1)').matches;      // phones and portrait windows: the portrait poster and the flat books
const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
const saveData = !!(navigator.connection && navigator.connection.saveData);
let gl2 = false;
try { gl2 = !!document.createElement('canvas').getContext('webgl2'); } catch (e) {}
let mode = params.get('mode') || ((small || reduced || saveData || !gl2) ? '2d' : '3d');
const setState = (s) => { body.dataset.state = s; };

const enterBtn = $('enter'), statusEl = $('status'), pctEl = enterBtn.querySelector('.pct'), labelEl = enterBtn.querySelector('.label');
const hotsEl = $('hots'), soundBtn = $('sound');

// ---------------------------------------------------------------- sound toggle
function syncSound() { const m = sound.isMuted(); soundBtn.setAttribute('aria-pressed', m ? 'true' : 'false'); soundBtn.setAttribute('aria-label', m ? 'Sound off, turn on' : 'Sound on, turn off'); }
soundBtn.addEventListener('click', () => sound.setMuted(!sound.isMuted()));
sound.onMute(syncSound); syncSound();

// ---------------------------------------------------------------- hotspot data (2D fallback + before 3D is ready)
const hot = { desk: null, mobile: null };
function toBox(v) {
  if (!v) return null;
  if (Array.isArray(v)) { const [a, b, c, d] = v; return c > a && d > b ? { x: a, y: b, w: c - a, h: d - b } : { x: a, y: b, w: c, h: d }; }
  if ('x0' in v) return { x: v.x0, y: v.y0, w: v.x1 - v.x0, h: v.y1 - v.y0 };
  if ('min' in v && 'max' in v) return { x: v.min[0], y: v.min[1], w: v.max[0] - v.min[0], h: v.max[1] - v.min[1] };
  if ('left' in v) return { x: v.left, y: v.top, w: v.width, h: v.height };
  return { x: v.x, y: v.y, w: v.w ?? v.width, h: v.h ?? v.height };
}
function parseHot(set) {
  const out = {};
  for (const [k, v] of Object.entries(set || {})) {
    const key = /untold|red|book3/i.test(k) ? 'red' : /code|blue|book1/i.test(k) ? 'blue' : /moving|green|book2/i.test(k) ? 'green' : null;
    if (key) out[key] = toBox(v);
  }
  return out;
}
async function loadHotspots() {
  try {
    const j = await (await fetch(base + 'hotspots.json')).json();
    const img = j.images || {};
    hot.desk = parseHot((img['poster.webp'] && img['poster.webp'].boxes) || j.poster || j.desktop);
    hot.mobile = parseHot((img['poster_mobile.webp'] && img['poster_mobile.webp'].boxes) || j.poster_mobile || j.mobile);
  } catch (e) { console.warn('[library] no hotspots.json', e.message); }
}
// map a poster-space box (0..1) to CSS % of the viewport (object-fit: cover)
function posterRect(b) {
  const img = $('poster').querySelector('img');
  const iw = img.naturalWidth || 1600, ih = img.naturalHeight || 900, vw = innerWidth, vh = innerHeight;
  const s = Math.max(vw / iw, vh / ih), w = iw * s, h = ih * s, ox = (vw - w) / 2, oy = (vh - h) / 2;
  return { x: ox + b.x * w, y: oy + b.y * h, w: b.w * w, h: b.h * h };
}
function placeHot(btn, r) { Object.assign(btn.style, { left: r.x + 'px', top: r.y + 'px', width: r.w + 'px', height: r.h + 'px' }); }
function makeHotButtons(onPick) {
  hotsEl.innerHTML = ''; hotsEl.classList.remove('off');
  const btns = {};
  for (const k of ORDER) {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'hot'; b.dataset.key = k;
    b.setAttribute('aria-label', `Open the book: ${TITLES[k]}`);
    b.innerHTML = `<span class="tip">${TITLES[k]}</span>`;
    b.addEventListener('click', e => { ui.kbd = e.detail === 0; onPick(k); });
    hotsEl.append(b); btns[k] = b;
  }
  return btns;
}

// ---------------------------------------------------------------- 2D mode
let manifest2d = null, book2d = null;
async function getManifest() { return manifest2d || (manifest2d = await (await fetch(PAGES + 'manifest.json')).json()); }
async function enter2D(note) {
  body.dataset.flat = '1';                       // flat books: the title strip stays over the poster
  setState('idle');
  if (note) statusEl.textContent = note;
  await loadHotspots();
  const set = (small ? hot.mobile : hot.desk) || hot.mobile || hot.desk || {};
  const btns = makeHotButtons(openFlat);
  const place = () => ORDER.forEach(k => set[k] ? (btns[k].hidden = false, placeHot(btns[k], posterRect(set[k]))) : (btns[k].hidden = true));
  place(); addEventListener('resize', place);
  const img = $('poster').querySelector('img'); if (!img.complete) img.addEventListener('load', place);
  hotsEl.querySelectorAll('.hot').forEach(h => h.classList.add('hover'));      // show the labels once, so phones see what is tappable
  setTimeout(() => hotsEl.querySelectorAll('.hot').forEach(h => h.classList.remove('hover')), 2600);
  getManifest().catch(() => {});
}
async function openFlat(key) {
  if (book2d) return;
  const mf = await getManifest();
  const { openBook2D } = await import('./book2d.js');
  hotsEl.classList.add('off');
  book2d = openBook2D({ root: $('book2d'), base: PAGES, manifest: mf, key: DATA[key], title: TITLES[key], onClose: () => { book2d = null; hotsEl.classList.remove('off'); } });
}

// ---------------------------------------------------------------- 3D mode
let S = null, flow = null;
const ui = {
  ob: null,
  setState(name, title) {
    setState(name);
    const reading = name === 'reading';
    $('read').hidden = !(reading || name === 'closing' || name === 'opening');
    if (title) $('readTitle').textContent = title;
    hotsEl.classList.toggle('off', name !== 'idle');
    body.classList.toggle('cursor-hand', false);
    if (name === 'idle') { ui.shade(0); const h = ui.opener && ui.kbd && hotsEl.querySelector(`.hot[data-key="${ui.opener}"]`); h && h.focus({ preventScroll: true }); ui.opener = null; }
  },
  shade(e) { $('shade').style.opacity = String(e); },
  onSpread(i, n, sp) {
    $('readCount').textContent = `${i + 1} / ${n}`;
    $('prev').disabled = i === 0; $('next').disabled = i === n - 1;
    const nav = $('bookLinks'); nav.innerHTML = '';
    sp.forEach(pg => (pg.links || []).forEach(l => { const a = document.createElement('a'); a.href = l.href; a.textContent = l.label || l.href; if (/^https?:/.test(l.href)) { a.target = '_blank'; a.rel = 'noopener'; } nav.append(a); }));
  },
  onVideo(unmuted) { $('hint').textContent = unmuted ? 'Sound is on. Click the video to mute.' : 'Click the video for sound. Drag a page or use the arrow keys.'; },
  bindBook(ob) { ui.ob = ob; $('prev').onclick = () => ob.prev(); $('next').onclick = () => ob.next(); $('close').onclick = () => flow.closeBook(); $('close').focus({ preventScroll: true }); },
  openLink(l) {
    const h = l.href;
    if (/^mailto:/.test(h)) location.href = h;
    else if (/^https?:/.test(h)) window.open(h, '_blank', 'noopener');
    else location.href = h;
  },
};

async function enter3D() {
  setState('loading');
  enterBtn.disabled = true; labelEl.textContent = 'Lighting the fire'; statusEl.textContent = '';
  const [{ createScene }, { createFlow }] = await Promise.all([import('./scene.js'), import('./flow.js')]);
  S = await createScene({ canvas: $('gl'), base, onProgress: p => { pctEl.textContent = Math.round(p * 100) + '%'; } });
  flow = createFlow({ S, base: PAGES, ui });
  S.start(); window.__lib = { S, flow };
  flow.prefetch().catch(() => {});
  // first frame, then crossfade poster -> live scene
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  body.dataset.ready = '1';
  setState('idle');
  // keyboard / screen reader buttons that follow the books
  const btns = makeHotButtons(k => flow.openBook(k));
  hotsEl.classList.add('kbd');                   // 3D: the canvas takes the pointer, these only serve the keyboard
  const followBooks = () => { if (flow.state.name !== 'idle') return; for (const k of ORDER) { const r = S.bookRect(k); if (!r) { btns[k].hidden = true; continue; } btns[k].hidden = false; placeHot(btns[k], { x: r.x * innerWidth, y: r.y * innerHeight, w: r.w * innerWidth, h: r.h * innerHeight }); } };
  followBooks(); setInterval(followBooks, 200);
  // pointer: hover glow + hand cursor, click to take the book down
  const canvas = $('gl'); let hovered = null, lastMove = 0;
  canvas.addEventListener('pointermove', e => {
    if (flow.state.name !== 'idle') return;
    const now = performance.now(); if (now - lastMove < 40) return; lastMove = now;
    const k = S.pickBook(e.clientX, e.clientY);
    if (k !== hovered) {
      if (hovered) S.books[hovered].glowTarget = 0;
      hovered = k; if (k) S.books[k].glowTarget = 1;
      body.classList.toggle('cursor-hand', !!k);
      hotsEl.querySelectorAll('.hot').forEach(h => h.classList.toggle('hover', h.dataset.key === k));
    }
  });
  canvas.addEventListener('pointerleave', () => { if (hovered) { S.books[hovered].glowTarget = 0; hovered = null; body.classList.remove('cursor-hand'); } });
  canvas.addEventListener('click', e => {
    if (flow.state.name !== 'idle') return;
    const k = S.pickBook(e.clientX, e.clientY);
    if (k) { S.books[k].glowTarget = 0; flow.openBook(k); }
  });
}

// ---------------------------------------------------------------- Enter
let prefetching = false;
const prefetch = () => { if (prefetching || mode !== '3d') return; prefetching = true; import('./scene.js').catch(() => {}); import('./flow.js').catch(() => {}); };
enterBtn.addEventListener('pointerenter', prefetch); enterBtn.addEventListener('focus', prefetch);
enterBtn.addEventListener('click', async () => {
  sound.startAudio(); soundBtn.hidden = false; syncSound();
  if (mode === '3d') {
    try { await enter3D(); }
    catch (err) {
      console.error('[library] 3D failed, falling back to the flat books', err);
      mode = '2d'; enterBtn.disabled = false; labelEl.textContent = 'Enter the library'; pctEl.textContent = '';
      await enter2D('The 3D scene would not load, so here are the flat books.');
    }
  } else { await enter2D(); }
});
if (mode === '2d' && (reduced || small)) { /* phones and reduced motion: poster first, Enter reveals the tappable books */ }
