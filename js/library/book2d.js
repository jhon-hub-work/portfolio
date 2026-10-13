// The same books as a flat, swipeable 2D book (phones, no WebGL2, reduced motion). No three.js, no 3D download.
// Pages are the very images the 3D book uses; the CSS turn is a hinge on the left edge.
import * as sound from './audio.js';

const ARROW_L = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m15 5-7 7 7 7"/></svg>';
const ARROW_R = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m9 5 7 7-7 7"/></svg>';

export function openBook2D({ root, base, manifest, key, title, onClose }) {
  const book = manifest.books[key];
  // flat page list: skip the blank endpapers, the red book is a single page
  const pages = [];
  book.spreads.forEach(sp => sp.forEach(p => { if (!/^blank/.test(p.img)) pages.push(p); }));
  root.innerHTML = '';
  root.hidden = false;
  const opener = document.activeElement;

  const top = el('div', 'b2-top'); const ttl = el('span', 'b2-title'); ttl.textContent = title;
  const close = el('button', 'b2-close'); close.type = 'button'; close.textContent = 'Put it back';
  top.append(ttl, close);
  const stage = el('div', 'b2-stage'), deck = el('div', 'b2-deck'); stage.append(deck);
  const nav = el('div', 'b2-nav');
  const prev = el('button'); prev.type = 'button'; prev.setAttribute('aria-label', 'Previous page'); prev.innerHTML = ARROW_L;
  const next = el('button'); next.type = 'button'; next.setAttribute('aria-label', 'Next page'); next.innerHTML = ARROW_R;
  const count = el('span', 'b2-count'); count.setAttribute('aria-live', 'polite');
  nav.append(prev, count, next);
  const links = el('div', 'b2-links');
  root.append(top, stage, links, nav);

  const els = pages.map((p, i) => {
    const pg = el('div', 'b2-page'); pg.style.zIndex = String(pages.length - i);
    const img = new Image(); img.alt = ''; img.decoding = 'async'; img.draggable = false;
    if (i < 3) img.src = base + p.img; else img.dataset.src = base + p.img;
    pg.append(img);
    (p.links || []).forEach(l => {
      const a = el('a', 'zone'); a.href = l.href; a.setAttribute('aria-label', l.label || l.href);
      if (/^https?:/.test(l.href)) { a.target = '_blank'; a.rel = 'noopener'; }
      Object.assign(a.style, { left: l.x * 100 + '%', top: l.y * 100 + '%', width: l.w * 100 + '%', height: l.h * 100 + '%' });
      pg.append(a);
    });
    if (p.video) {
      const v = el('div', 'vid'); const f = p.video;
      Object.assign(v.style, { left: f.x * 100 + '%', top: f.y * 100 + '%', width: f.w * 100 + '%', height: f.h * 100 + '%' });
      const vid = document.createElement('video'); vid.muted = true; vid.loop = true; vid.playsInline = true; vid.setAttribute('playsinline', ''); vid.preload = 'none'; vid.poster = f.poster;
      const btn = el('button'); btn.type = 'button'; btn.textContent = 'Tap for sound';
      v.append(vid, btn);
      v.addEventListener('click', () => { vid.muted = !vid.muted; btn.textContent = vid.muted ? 'Tap for sound' : 'Mute'; sound.duck(!vid.muted); vid.play().catch(() => {}); });
      pg.append(v); pg._vid = vid; pg._src = f.src;
    }
    deck.append(pg);
    return pg;
  });

  let cur = 0;
  function show(i, animate = true) {
    cur = Math.max(0, Math.min(pages.length - 1, i));
    els.forEach((pg, k) => {
      pg.classList.toggle('turned', k < cur);
      pg.style.transform = ''; pg.style.setProperty('--turn', 0);
      pg.inert = k !== cur;                             // only the current page takes taps / focus
      if (Math.abs(k - cur) <= 2) { const im = pg.firstChild; if (im.dataset.src) { im.src = im.dataset.src; delete im.dataset.src; } }
      if (pg._vid) {
        if (k === cur) { if (!pg._vid.getAttribute('src')) pg._vid.src = pg._src; pg._vid.play().catch(() => {}); }
        else { pg._vid.pause(); if (!pg._vid.muted) { pg._vid.muted = true; sound.duck(false); } if (pg._vid.getAttribute('src')) { pg._vid.removeAttribute('src'); pg._vid.load(); } }     // swiping past a reel stops its download
      }
    });
    count.textContent = pages.length > 1 ? `${cur + 1} / ${pages.length}` : '';
    prev.disabled = cur === 0; next.disabled = cur === pages.length - 1;
    nav.style.visibility = pages.length > 1 ? 'visible' : 'hidden';
    if (animate && pages.length > 1) sound.paper(1);
    const cl = pages[cur].links || [];
    links.innerHTML = '';
    cl.forEach(l => { const a = el('a'); a.href = l.href; a.textContent = l.label || l.href; if (/^https?:/.test(l.href)) { a.target = '_blank'; a.rel = 'noopener'; } links.append(a); });
  }
  prev.onclick = () => show(cur - 1); next.onclick = () => show(cur + 1);

  // swipe: the page follows the finger around its left edge
  let drag = null;
  deck.addEventListener('pointerdown', e => { if (e.target.closest('a,button')) return; drag = { x: e.clientX, id: e.pointerId, dx: 0, moved: false }; });
  window.addEventListener('pointermove', onMove); window.addEventListener('pointerup', onUp); window.addEventListener('pointercancel', onUp);
  function onMove(e) {
    if (!drag) return;
    drag.dx = e.clientX - drag.x;
    if (!drag.moved && Math.abs(drag.dx) < 8) return;
    drag.moved = true;
    const w = deck.clientWidth, f = Math.min(1, Math.abs(drag.dx) / (w * 0.8));
    if (drag.dx < 0 && cur < pages.length - 1) { const pg = els[cur]; pg.classList.add('dragging'); pg.style.transform = `rotateY(${-102 * f}deg)`; pg.style.setProperty('--turn', f); drag.pg = pg; }
    else if (drag.dx > 0 && cur > 0) { const pg = els[cur - 1]; pg.classList.add('dragging'); pg.classList.remove('turned'); pg.style.opacity = 1; pg.style.transform = `rotateY(${-102 * (1 - f)}deg)`; pg.style.setProperty('--turn', 1 - f); drag.pg = pg; }
  }
  function onUp() {
    if (!drag) return;
    const d = drag; drag = null;
    if (d.pg) d.pg.classList.remove('dragging'), d.pg.style.opacity = '';
    if (!d.moved) return;
    const w = deck.clientWidth, go = Math.abs(d.dx) > w * 0.22;
    if (d.dx < 0 && go) show(cur + 1); else if (d.dx > 0 && go) show(cur - 1); else show(cur, false);
  }
  const onKey = e => { if (e.key === 'ArrowRight') show(cur + 1); else if (e.key === 'ArrowLeft') show(cur - 1); else if (e.key === 'Escape') shut(); };
  window.addEventListener('keydown', onKey);
  function shut() {
    window.removeEventListener('pointermove', onMove); window.removeEventListener('pointerup', onUp); window.removeEventListener('pointercancel', onUp); window.removeEventListener('keydown', onKey);
    els.forEach(pg => { if (pg._vid) { pg._vid.pause(); pg._vid.removeAttribute('src'); pg._vid.load(); } });
    sound.duck(false);
    root.classList.remove('show');
    setTimeout(() => { root.hidden = true; root.innerHTML = ''; opener && opener.focus && opener.focus(); onClose && onClose(); }, 400);
  }
  close.onclick = shut;
  show(0, false);
  requestAnimationFrame(() => { root.classList.add('show'); close.focus({ preventScroll: true }); });
  return { shut };
}

function el(tag, cls) { const e = document.createElement(tag); if (cls) e.className = cls; return e; }
