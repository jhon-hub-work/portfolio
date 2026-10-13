// Pointer + keyboard control of an OpenBook: hover cursor, click links, drag a leaf with the pointer, click a
// page edge to turn, arrow keys. Used by the live site and by the test page.
import * as THREE from 'three';

export class BookUI {
  constructor({ canvas, getCamera, book, onClose, onLink }) {
    this.canvas = canvas; this.getCamera = getCamera; this.book = book; this.onClose = onClose; this.onLink = onLink;
    this.ray = new THREE.Raycaster(); this.ndc = new THREE.Vector2();
    this.down = null; this.dragging = false; this.active = false;
    this.h = {
      move: e => this.move(e), down: e => this.pdown(e), up: e => this.pup(e), cancel: () => this.cancel(), key: e => this.key(e),
    };
  }
  attach() {
    if (this.active) return; this.active = true;
    const c = this.canvas;
    c.addEventListener('pointermove', this.h.move); c.addEventListener('pointerdown', this.h.down);
    window.addEventListener('pointerup', this.h.up); c.addEventListener('pointercancel', this.h.cancel);
    window.addEventListener('keydown', this.h.key);
  }
  detach() {
    if (!this.active) return; this.active = false;
    const c = this.canvas;
    c.removeEventListener('pointermove', this.h.move); c.removeEventListener('pointerdown', this.h.down);
    window.removeEventListener('pointerup', this.h.up); c.removeEventListener('pointercancel', this.h.cancel);
    window.removeEventListener('keydown', this.h.key);
    c.style.cursor = '';
  }
  cast(e) {
    const r = this.canvas.getBoundingClientRect();
    this.ndc.set(((e.clientX - r.left) / r.width) * 2 - 1, -(((e.clientY - r.top) / r.height) * 2 - 1));
    this.ray.setFromCamera(this.ndc, this.getCamera());
    return this.ray;
  }
  move(e) {
    const b = this.book;
    if (this.down) {
      const dx = e.clientX - this.down.x, dy = e.clientY - this.down.y;
      if (!this.dragging && Math.hypot(dx, dy) > 7 && this.down.side) {
        const dir = this.down.side === 'R' ? 1 : -1;
        if (b.dragStart(dir)) { this.dragging = true; this.dir = dir; this.canvas.style.cursor = 'grabbing'; }
      }
      if (this.dragging) {
        const x = b.planeX(this.cast(e));
        const th = Math.acos(Math.max(-1, Math.min(1, x / b.W)));
        const p = this.dir > 0 ? th / Math.PI : 1 - th / Math.PI;
        this.vel = p - (this.lastP == null ? p : this.lastP); this.lastP = p;
        b.dragTo(p);
      }
      return;
    }
    const hit = b.pick(this.cast(e));
    const link = b.linkAt(hit), vid = b.videoAt(hit);
    this.canvas.style.cursor = link || vid ? 'pointer' : hit ? (b.canTurn(hit.side === 'R' ? 1 : -1) ? 'grab' : 'default') : 'default';
    this.hover = link;
  }
  pdown(e) {
    if (e.button !== 0) return;
    const hit = this.book.pick(this.cast(e));
    this.down = { x: e.clientX, y: e.clientY, t: performance.now(), hit, side: hit && hit.side };
    this.lastP = null; this.vel = 0;
    try { this.canvas.setPointerCapture(e.pointerId); } catch (err) {}
  }
  pup(e) {
    const d = this.down; if (!d) return;
    this.down = null;
    const b = this.book;
    if (this.dragging) { this.dragging = false; this.lastP = null; b.dragEnd(Math.sign(this.vel)); this.canvas.style.cursor = 'grab'; return; }
    if (e.target !== this.canvas) return;
    if (!d.hit) return;
    const link = b.linkAt(d.hit), vid = b.videoAt(d.hit);
    if (link) { this.onLink && this.onLink(link); return; }
    if (vid) { b.toggleVideoSound(); return; }
    b.isBusy() || (d.side === 'R' ? b.next() : b.prev());
  }
  cancel() { if (this.dragging) { this.book.dragEnd(0); } this.dragging = false; this.down = null; }
  key(e) {
    const b = this.book;
    if (e.key === 'ArrowRight' || e.key === 'PageDown') { b.next(); e.preventDefault(); }
    else if (e.key === 'ArrowLeft' || e.key === 'PageUp') { b.prev(); e.preventDefault(); }
    else if (e.key === 'Escape') { this.onClose && this.onClose(); }
  }
}
