// The open book: real 3D page turns.
//
// Frame ("OB"): origin on the spine line at mid-height and mid-thickness, +x runs across the spread (to the
// right), +y is up the page, +z comes out of the pages toward the reader. The two page piles sit on the inner
// faces of the covers (z0). Every leaf is a subdivided strip bent by a curl: the tangent angle along the leaf is
//    a(s) = theta + B*sin(2*theta)*(s/W)^2 + gutter dip
// so the free edge leads the lift and trails the landing, the way a real page does. Pile tops use the very same
// function with the leaf at rest, so a leaf and the pile under it coincide exactly.
//
// Covers: when the real book mesh is passed in, three clipped clones of it (front board, back board, spine) are
// used, so the cover that swings open is the actual leather with its gold foil. Otherwise simple boards.
import * as THREE from 'three';

const COVER_T = 0.0035, SQUARE = 0.0035;
const NU = 44, NV = 6;              // leaf resolution along / across
const Z_G = 0.012;                  // height of the gutter above the inner cover face
const DIP_W = 0.04;                 // how far from the spine the pages dive into the gutter
const B_MAX = 1.1;                  // curl, radians
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const easeIO = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

function dipAngle(s, amp) {
  const u = Math.min(1, s / DIP_W);
  return Math.atan((amp * 6 * u * (1 - u)) / DIP_W);
}
// curve of a leaf in the xz plane (hinge at the origin) for hinge angle theta
function profile(xs, zs, W, theta, bend, ampR, ampL) {
  const c = Math.cos(theta), ds = W / NU;
  let x = 0, z = 0;
  xs[0] = 0; zs[0] = 0;
  for (let k = 0; k < NU; k++) {
    const s = (k + 0.5) * ds, u = s / W;
    const dip = dipAngle(s, c >= 0 ? ampR : ampL) * c;
    const a = theta + bend * u * u + dip;
    x += Math.cos(a) * ds; z += Math.sin(a) * ds;
    xs[k + 1] = x; zs[k + 1] = z;
  }
}

function edgeTexture() {
  const c = document.createElement('canvas'); c.width = 4; c.height = 128;
  const g = c.getContext('2d');
  for (let y = 0; y < 128; y++) {
    const v = 196 + Math.floor(Math.random() * 38) - (y % 3 === 0 ? 22 : 0);
    g.fillStyle = `rgb(${v},${Math.floor(v * 0.9)},${Math.floor(v * 0.68)})`; g.fillRect(0, y, 4, 1);
  }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// ---------------------------------------------------------------- a pile of pages (top surface + edges)
class Pile {
  constructor(side, W, H, edgeMat, topMat) {
    this.side = side; this.W = W; this.H = H;
    this.xs = new Float32Array(NU + 1); this.zs = new Float32Array(NU + 1);
    const nTop = (NU + 1) * 2, nEnd = (NU + 1) * 2, nFore = 4;
    this.nTop = nTop;
    const nv = nTop + nFore + nEnd * 2;
    this.pos = new Float32Array(nv * 3); this.uv = new Float32Array(nv * 2);
    const idx = [];
    const R = side === 'R';
    for (let k = 0; k < NU; k++) {            // top
      const a = 2 * k, b = 2 * k + 1, c = 2 * k + 2, d = 2 * k + 3;
      if (R) idx.push(a, c, d, a, d, b); else idx.push(a, d, c, a, b, d);
    }
    const nTopIdx = idx.length;
    let o = nTop;
    // fore edge quad: bottom(-H/2), bottom(+H/2), top(-H/2), top(+H/2)
    if (R) idx.push(o, o + 1, o + 3, o, o + 3, o + 2); else idx.push(o, o + 3, o + 1, o, o + 2, o + 3);
    o += nFore;
    for (let e = 0; e < 2; e++) {             // end faces y = -H/2 (e=0), +H/2 (e=1): vertex pairs (base, top)
      for (let k = 0; k < NU; k++) {
        const a = o + 2 * k, b = o + 2 * k + 1, c = o + 2 * k + 2, d = o + 2 * k + 3;
        const flip = (R ? 1 : -1) * (e === 0 ? 1 : -1);
        if (flip > 0) idx.push(a, c, d, a, d, b); else idx.push(a, d, c, a, b, d);
      }
      o += nEnd;
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3));
    g.setAttribute('uv', new THREE.BufferAttribute(this.uv, 2));
    this.col = new Float32Array(nv * 3).fill(1);
    g.setAttribute('color', new THREE.BufferAttribute(this.col, 3));
    g.setIndex(idx);
    g.addGroup(0, nTopIdx, 0); g.addGroup(nTopIdx, idx.length - nTopIdx, 1);
    this.geo = g;
    this.mesh = new THREE.Mesh(g, [topMat, edgeMat]);
    this.mesh.frustumCulled = false;
    this.topIndexCount = nTopIdx;
  }
  // thickness = nominal amount of pages stacked on the base (metres)
  update(thickness) {
    const { W, H, side, xs, zs, pos, uv } = this;
    const R = side === 'R';
    profile(xs, zs, W, R ? 0 : Math.PI, 0, thickness - Z_G, thickness - Z_G);
    const set = (i, x, y, z, u, v) => { pos[i * 3] = x; pos[i * 3 + 1] = y; pos[i * 3 + 2] = z; uv[i * 2] = u; uv[i * 2 + 1] = v; };
    for (let k = 0; k <= NU; k++) {
      const u = R ? k / NU : 1 - k / NU, zt = Z_G + zs[k];
      set(2 * k, xs[k], -H / 2, zt, u, 0); set(2 * k + 1, xs[k], H / 2, zt, u, 1);
    }
    let o = this.nTop;
    const zt = Z_G + zs[NU], xe = xs[NU], REP = 60;
    set(o, xe, -H / 2, 0, 0, 0); set(o + 1, xe, H / 2, 0, 1, 0); set(o + 2, xe, -H / 2, zt, 0, zt * REP); set(o + 3, xe, H / 2, zt, 1, zt * REP);
    o += 4;
    for (let e = 0; e < 2; e++) {
      const y = e === 0 ? -H / 2 : H / 2;
      for (let k = 0; k <= NU; k++) {
        const z = Z_G + zs[k];
        set(o + 2 * k, xs[k], y, 0, k / NU, 0); set(o + 2 * k + 1, xs[k], y, z, k / NU, z * REP);
      }
      o += (NU + 1) * 2;
    }
    this.geo.attributes.position.needsUpdate = true; this.geo.attributes.uv.needsUpdate = true;
    this.geo.computeVertexNormals();
  }
  // soft shadow of the turning leaf on this pile's top surface (vertex colours); leaf = {xs, zs} in the same frame
  shade(leaf) {
    const { xs, zs, col } = this;
    for (let k = 0; k <= NU; k++) {
      let v = 1;
      if (leaf) {
        const x = xs[k], z = Z_G + zs[k];
        let top = -1e9;
        for (let j = 0; j < NU; j++) {
          const a = leaf.xs[j], b = leaf.xs[j + 1];
          if ((x >= a && x <= b) || (x <= a && x >= b)) { const t = a === b ? 0 : (x - a) / (b - a); top = Math.max(top, Z_G + leaf.zs[j] + t * (leaf.zs[j + 1] - leaf.zs[j])); }
        }
        if (top > -1e8) { const dz = Math.max(0, top - z); v = 1 - 0.5 * Math.exp(-dz / 0.045); }
      }
      for (const i of [2 * k, 2 * k + 1]) { col[i * 3] = v; col[i * 3 + 1] = v; col[i * 3 + 2] = v; }
    }
    this.geo.attributes.color.needsUpdate = true;
  }
}

// ---------------------------------------------------------------- the turning leaf
class Leaf {
  constructor(W, H, frontMat, backMat) {
    this.W = W; this.H = H;
    const nv = (NU + 1) * (NV + 1);
    this.pos = new Float32Array(nv * 3);
    const uvF = new Float32Array(nv * 2), uvB = new Float32Array(nv * 2);
    for (let r = 0; r <= NV; r++) for (let k = 0; k <= NU; k++) {
      const i = r * (NU + 1) + k;
      uvF[i * 2] = k / NU; uvF[i * 2 + 1] = r / NV;
      uvB[i * 2] = 1 - k / NU; uvB[i * 2 + 1] = r / NV;
    }
    const idx = [];
    for (let r = 0; r < NV; r++) for (let k = 0; k < NU; k++) {
      const a = r * (NU + 1) + k, b = a + 1, c = a + NU + 1, d = c + 1;
      idx.push(a, b, d, a, d, c);
    }
    const posAttr = new THREE.BufferAttribute(this.pos, 3);
    const mk = uv => { const g = new THREE.BufferGeometry(); g.setAttribute('position', posAttr); g.setAttribute('uv', new THREE.BufferAttribute(uv, 2)); g.setIndex(idx); return g; };
    this.gF = mk(uvF); this.gB = mk(uvB);
    this.group = new THREE.Group();
    this.front = new THREE.Mesh(this.gF, frontMat); this.back = new THREE.Mesh(this.gB, backMat);
    this.front.frustumCulled = this.back.frustumCulled = false;
    this.group.add(this.front, this.back);
    this.xs = new Float32Array(NU + 1); this.zs = new Float32Array(NU + 1);
  }
  update(theta, ampR, ampL) {
    const { W, H, xs, zs, pos } = this;
    const bBase = B_MAX * Math.sin(2 * theta);
    for (let r = 0; r <= NV; r++) {
      const yn = (r / NV) * 2 - 1;                      // -1 bottom .. +1 top
      profile(xs, zs, W, theta, bBase * (1 + 0.32 * yn), ampR, ampL);
      for (let k = 0; k <= NU; k++) {
        const i = r * (NU + 1) + k;
        pos[i * 3] = xs[k]; pos[i * 3 + 1] = yn * H / 2; pos[i * 3 + 2] = Z_G + zs[k] + 0.0005;
      }
    }
    this.gF.attributes.position.needsUpdate = true;
    this.gF.computeVertexNormals(); this.gB.computeVertexNormals();
  }
  // middle row of the leaf as {xs, zs} (leaf-group frame) for the shadow pass
  mid() {
    const r = NV >> 1, xs = this._mx || (this._mx = new Float32Array(NU + 1)), zs = this._mz || (this._mz = new Float32Array(NU + 1));
    for (let k = 0; k <= NU; k++) { const i = r * (NU + 1) + k; xs[k] = this.pos[i * 3]; zs[k] = this.pos[i * 3 + 2] - Z_G; }
    return { xs, zs };
  }
}

// ---------------------------------------------------------------- OpenBook
export class OpenBook {
  /**
   * @param {object} o
   * @param {{t:number,h:number,d:number}} o.dims   closed book size in metres (spine thickness, height, depth)
   * @param {object} o.data  manifest book: { spreads: [[{img, links, video}, {img, links, video}], ...] }
   * @param {string} o.baseUrl  folder of the page images
   * @param {THREE.Mesh|null} o.shell  the real closed book mesh (leather + foil), or null for plain boards
   * @param {THREE.Mesh|null} o.pagesMesh  the closed book's page block (hidden while open)
   * @param {number} o.anisotropy
   * @param {object} o.hooks  { paper(speed), onChange(), link(href), video(videoEl, on) }
   */
  constructor(o) {
    this.dims = o.dims; this.data = o.data; this.baseUrl = o.baseUrl; this.hooks = o.hooks || {};
    this.aniso = o.anisotropy || 4; this.boost = 1;
    const { t, h, d } = o.dims;
    this.W = d - 2 * SQUARE; this.H = h - 2 * SQUARE;
    this.z0 = -(t / 2 - COVER_T);
    this.Ttot = t - 2 * COVER_T - 0.004;
    this.N = o.data.spreads.length;          // spreads
    this.spread = 0; this.turn = null; this.cover = 0; this.coverTarget = 0;
    this.texCache = new Map(); this.loader = new THREE.TextureLoader();
    this.shell = o.shell || null; this.pagesMesh = o.pagesMesh || null;
    this.paperColor = new THREE.Color(0xe9dcbc);
    this.root = new THREE.Group();            // add this to the shell mesh (or the scene in tests)

    // --- materials
    this.edgeTex = edgeTexture(); this.edgeTex.repeat.set(1, 1);
    const edgeMat = new THREE.MeshStandardMaterial({ map: this.edgeTex, roughness: 0.95, color: 0xc9b890 });
    this.mk = () => new THREE.MeshStandardMaterial({ color: this.paperColor, roughness: 0.92, metalness: 0, emissive: 0x000000 });
    this.mTopR = this.mk(); this.mTopL = this.mk(); this.mTopR.vertexColors = true; this.mTopL.vertexColors = true;
    this.mLeafF = this.mk(); this.mLeafB = this.mk(); this.mLeafB.side = THREE.BackSide; this.mLeafF.side = THREE.FrontSide;
    this.pageMats = [this.mTopR, this.mTopL, this.mLeafF, this.mLeafB];

    // --- geometry holders
    this.ob = new THREE.Group(); this.root.add(this.ob);          // OB frame (placed in attachTo)
    this.pileR = new Pile('R', this.W, this.H, edgeMat, this.mTopR);
    this.pileL = new Pile('L', this.W, this.H, edgeMat, this.mTopL);
    this.leaf = new Leaf(this.W, this.H, this.mLeafF, this.mLeafB);
    this.ob.add(this.pileR.mesh); this.pileR.mesh.position.z = this.z0;
    this.leaf.group.position.z = this.z0; this.ob.add(this.leaf.group);
    this.leaf.group.visible = false;

    // --- covers
    this.buildCovers(o);
    this.attachTo(o.parent || null);
    this.setSpread(0, true);
    this.applyCover(0);
    this.root.visible = false;
    // video
    this.videoEl = null; this.videoMesh = null; this.videoTex = null;
  }

  // places OB (and the cover pivots) inside the shell mesh frame, from its bounding box
  attachTo(parent) {
    const { t, h } = this.dims;
    this.frame = this.frame || { cx: 0, minY: 0, spineZ: 0 };
    const f = this.frame;
    this.ob.position.set(f.cx, f.minY + h / 2, f.spineZ); this.ob.rotation.set(0, Math.PI / 2, 0);
    this.hinge.position.set(f.cx, 0, f.spineZ);
    this.leftHolder.position.set(0, f.minY + h / 2, 0); this.leftHolder.rotation.set(0, -Math.PI / 2, 0);
    this.spinePiv.position.set(f.cx - t / 2, 0, 0);
    if (parent) parent.add(this.root);
  }

  buildCovers(o) {
    const { t, h, d } = o.dims;
    this.hinge = new THREE.Group();           // front board + left pile, swings 0..180 degrees about the spine
    this.spinePiv = new THREE.Group();        // spine, squashed flat as the book opens
    this.backHolder = new THREE.Group();
    this.leftHolder = new THREE.Group();
    this.hinge.add(this.leftHolder);
    this.leftHolder.add(this.pileL.mesh); this.pileL.mesh.position.z = this.z0;
    this.root.add(this.hinge, this.spinePiv, this.backHolder);
    this.planes = [];
    const frame = this.frame = { cx: 0, minY: 0, spineZ: 0 };
    const mesh = this.shell;
    let ok = false;
    if (mesh && mesh.geometry) {
      const g = mesh.geometry; g.computeBoundingBox();
      const b = g.boundingBox, sz = new THREE.Vector3(); b.getSize(sz);
      const near = (a, c) => Math.abs(a - c) < 0.25 * c;
      ok = near(sz.x, t) && near(sz.y, h) && near(sz.z, d);
      if (!ok) console.warn('[book3d] shell bbox does not match dims; using plain boards', sz, o.dims);
      else {
        frame.cx = (b.min.x + b.max.x) / 2; frame.minY = b.min.y; frame.spineZ = b.max.z;
        const thr = 0.17 * t + 0.006;          // spine sagitta + 6 mm: where the board starts behind the spine arc
        const mat = mesh.material;
        const part = (name, planes) => {
          const ms = (Array.isArray(mat) ? mat : [mat]).map(m => { const c = m.clone(); c.clippingPlanes = planes.map(p => p.clone()); return c; });
          const cm = new THREE.Mesh(g, Array.isArray(mat) ? ms : ms[0]);
          cm.userData.localPlanes = planes; cm.frustumCulled = false; cm.name = name;
          this.planes.push(cm);
          return cm;
        };
        const cx = frame.cx, sz0 = frame.spineZ;
        const P = (nx, ny, nz, c) => new THREE.Plane(new THREE.Vector3(nx, ny, nz), c);
        // keep-halfspaces in mesh-local space: n.p + c >= 0
        const front = part('front', [P(1, 0, 0, -cx), P(0, 0, -1, sz0 - thr)]);
        const back = part('back', [P(-1, 0, 0, cx), P(0, 0, -1, sz0 - thr)]);
        const spine = part('spine', [P(0, 0, 1, -(sz0 - thr))]);
        // inside the pivots the clone must sit at the original place: offset by -pivot
        front.position.set(-cx, 0, -sz0); this.hinge.add(front);
        back.position.set(0, 0, 0); this.backHolder.add(back);
        spine.position.set(-(cx - t / 2), 0, 0); this.spinePiv.add(spine);
        this.parts = { front, back, spine };
        this.hingeOffset = new THREE.Vector3(cx, 0, sz0);
        this.closedMat = mesh.material;
      }
    }
    if (!ok) {
      // plain leather boards (also used by the test page)
      const leather = new THREE.MeshStandardMaterial({ color: 0x23365e, roughness: 0.7 });
      const bx = (w, hh, dd, m) => new THREE.Mesh(new THREE.BoxGeometry(w, hh, dd), m);
      frame.cx = 0; frame.minY = 0; frame.spineZ = 0;
      const front = bx(COVER_T, h, d, leather); front.position.set(t / 2 - COVER_T / 2, h / 2, -d / 2);
      const back = bx(COVER_T, h, d, leather); back.position.set(-t / 2 + COVER_T / 2, h / 2, -d / 2);
      const spine = bx(t, h, 0.012, leather); spine.position.set(0, h / 2, -0.006);
      front.position.sub(new THREE.Vector3(0, 0, 0)); this.hinge.add(front);
      this.backHolder.add(back); this.spinePiv.add(spine);
      spine.position.x += t / 2;                                   // pivot sits on the back plane
      this.parts = { front, back, spine };
      this.hingeOffset = new THREE.Vector3(0, 0, 0);
    }
    this.hasShell = ok;
  }

  // ------------------------------------------------------------ textures
  tex(name) {
    if (!name) return null;
    let t = this.texCache.get(name);
    if (!t) {
      t = this.loader.load(this.baseUrl + name, () => { t.userData.loaded = true; this.refreshMaps(); this.hooks.onChange && this.hooks.onChange(); });
      t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = this.aniso;
      t.userData = { loaded: false };
      this.texCache.set(name, t);
    }
    return t;
  }
  // a page map is only shown once its image has arrived; until then the leaf is plain paper
  setMap(mat, name) { mat.userData.want = name; this.applyMap(mat); }
  applyMap(mat) {
    const name = mat.userData.want, t = name ? this.texCache.get(name) || this.tex(name) : null;
    const on = !!(t && t.userData.loaded);
    mat.map = on ? t : null; mat.emissiveMap = on ? t : null;
    mat.emissive.setRGB(0.36 * this.boost, 0.34 * this.boost, 0.30 * this.boost);
    mat.color.set(on ? 0xffffff : this.paperColor.getHex());
    mat.needsUpdate = true;
  }
  refreshMaps() { this.pageMats.forEach(m => this.applyMap(m)); }
  page(spread, side) { const s = this.data.spreads[spread]; return s && s[side === 'L' ? 0 : 1]; }
  prefetch(i) {                                 // keep the nearby spreads in memory, free the far ones
    const keep = new Set();
    for (let k = i - 1; k <= i + 2; k++) { const s = this.data.spreads[k]; if (s) { keep.add(s[0].img); keep.add(s[1].img); this.tex(s[0].img); this.tex(s[1].img); } }
    for (const [name, t] of this.texCache) if (!keep.has(name) && !this.inUse(name)) { t.dispose(); this.texCache.delete(name); }
  }
  inUse(name) { return this.pageMats.some(m => m.userData.want === name); }

  // ------------------------------------------------------------ thickness bookkeeping
  thR(s) { return this.Ttot * (1 - s / Math.max(1, this.N - 1)) + 0.002; }
  thL(s) { return this.Ttot * (s / Math.max(1, this.N - 1)) + 0.002; }

  setSpread(i, force) {
    this.spread = clamp(i, 0, this.N - 1);
    const s = this.spread;
    this.setMap(this.mTopR, this.page(s, 'R').img); this.setMap(this.mTopL, this.page(s, 'L').img);
    this.pileR.update(this.thR(s)); this.pileL.update(this.thL(s)); this.pileR.shade(null); this.pileL.shade(null);
    this.leaf.group.visible = false; this.turn = null;
    this.prefetch(s);
    this.syncVideo();
    this.hooks.spread && this.hooks.spread(this.spread, this.data.spreads[this.spread]);
    this.hooks.onChange && this.hooks.onChange();
  }

  // ------------------------------------------------------------ turning
  canTurn(dir) { return dir > 0 ? this.spread < this.N - 1 : this.spread > 0; }
  beginTurn(dir) {
    if (this.turn || !this.canTurn(dir) || this.cover < 0.999) return false;
    const i = this.spread, j = i + dir;
    this.hideVideo();
    // textures: the leaf carries R_i / L_{i+1} (forward) or R_{i-1} / L_i (backward)
    const lo = dir > 0 ? i : j;
    this.setMap(this.mLeafF, this.page(lo, 'R').img); this.setMap(this.mLeafB, this.page(lo + 1, 'L').img);
    if (dir > 0) { this.setMap(this.mTopR, this.page(j, 'R').img); }   // revealed under the lifting leaf
    else { this.setMap(this.mTopL, this.page(j, 'L').img); }
    this.turn = { dir, p: 0, from: i, to: j, target: null, dragging: false, t: 0, dur: 0.9, p0: 0, speed: 1 };
    this.leaf.group.visible = true;
    this.prefetch(j);
    return true;
  }
  // animate the open turn to its end (1) or back (0)
  finishTurn(target, dur) {
    const T = this.turn; if (!T) return;
    T.dragging = false; T.target = target; T.p0 = T.p; T.t = 0;
    T.dur = dur || (0.35 + 0.55 * Math.abs(target - T.p));
    T.speed = 1.2 / T.dur;
    if (target === 1 && this.hooks.paper) this.hooks.paper(T.speed);
  }
  next(dur) { if (this.turn) return false; if (!this.beginTurn(1)) return false; this.finishTurn(1, dur); return true; }
  prev(dur) { if (this.turn) return false; if (!this.beginTurn(-1)) return false; this.finishTurn(1, dur); return true; }
  goto(i, fast) {                                // chain of quick turns
    i = clamp(i, 0, this.N - 1);
    this.gotoTarget = i; this.gotoFast = fast;
  }
  isBusy() { return !!this.turn || this.cover !== this.coverTarget || this.gotoTarget != null && this.gotoTarget !== this.spread; }

  // drag: p follows the pointer (0..1 of the turn)
  dragStart(dir) { if (!this.beginTurn(dir)) return false; this.turn.dragging = true; return true; }
  dragTo(p) { if (this.turn && this.turn.dragging) { this.turn.speed = Math.abs(p - this.turn.p) * 30; this.turn.p = clamp(p); this.applyTurn(); } }
  dragEnd(velocitySign) {
    const T = this.turn; if (!T || !T.dragging) return;
    const go = T.p > 0.5 || (velocitySign > 0 && T.p > 0.2);
    this.finishTurn(go ? 1 : 0);
  }

  applyTurn() {
    const T = this.turn; if (!T) return;
    const { dir, p } = T, i = T.from, j = T.to;
    const theta = dir > 0 ? Math.PI * p : Math.PI * (1 - p);
    // thicknesses: the pile the leaf leaves shrinks in the first half, the pile it lands on grows in the second
    const e1 = smooth(0, 0.45, p), e2 = smooth(0.55, 1, p);
    const lerp = (a, b, t) => a + (b - a) * t;
    let tR, tL, ampR, ampL;
    if (dir > 0) { tR = lerp(this.thR(i), this.thR(j), e1); tL = lerp(this.thL(i), this.thL(j), e2); ampR = this.thR(i) - Z_G; ampL = this.thL(j) - Z_G; }
    else { tL = lerp(this.thL(i), this.thL(j), e1); tR = lerp(this.thR(i), this.thR(j), e2); ampL = this.thL(i) - Z_G; ampR = this.thR(j) - Z_G; }
    this.pileR.update(tR); this.pileL.update(tL);
    this.leaf.update(theta, ampR, ampL);
    const mid = this.leaf.mid(); this.pileR.shade(mid); this.pileL.shade(mid);
    this.hooks.onChange && this.hooks.onChange();
  }

  completeTurn() {
    const T = this.turn; this.turn = null;
    this.leaf.group.visible = false;
    this.setSpread(T.to);
  }

  // ------------------------------------------------------------ cover
  open(on) { this.coverTarget = on ? 1 : 0; if (on) this.root.visible = true; }
  applyCover(c) {
    this.cover = c;
    const e = easeIO(c);
    this.hinge.rotation.y = -Math.PI * e;
    // the spine flattens onto the back board as the book opens
    this.spinePiv.scale.x = 1 - 0.96 * e;
    this.pileR.mesh.visible = c > 0.001; this.pileL.mesh.visible = c > 0.001;
    if (this.hasShell) {
      const mesh = this.shell;
      if (c > 0.0005) {
        if (mesh.material !== this.hiddenMat) { this.hiddenMat = this.hiddenMat || new THREE.MeshBasicMaterial({ visible: false }); this.closedMat = this.closedMat || mesh.material; mesh.material = this.hiddenMat; }
        Object.values(this.parts).forEach(p => p.parent.visible = true);
        if (this.pagesMesh) this.pagesMesh.visible = false;
      } else if (this.coverTarget === 0) {
        mesh.material = this.closedMat;
        Object.values(this.parts).forEach(p => p.parent.visible = false);
        if (this.pagesMesh) this.pagesMesh.visible = true;
        this.root.visible = false;
      }
    }
    this.hooks.onChange && this.hooks.onChange();
  }

  // ------------------------------------------------------------ per frame
  update(dt) {
    // cover
    if (this.cover !== this.coverTarget) {
      const dir = Math.sign(this.coverTarget - this.cover);
      this.cover = clamp(this.cover + dir * dt / 1.25, 0, 1);
      if (Math.abs(this.cover - this.coverTarget) < 1e-4) this.cover = this.coverTarget;
      this.applyCover(this.cover);
      if (this.cover === this.coverTarget && this.cover === 0) { this.root.visible = this.shell ? false : true; this.syncVideo(); }
      if (this.cover === 1) this.syncVideo();
    }
    // clip planes follow their clones
    for (const cm of this.planes) {
      cm.updateWorldMatrix(true, false);
      const lp = cm.userData.localPlanes;
      const mats = Array.isArray(cm.material) ? cm.material : [cm.material];
      for (const m of mats) m.clippingPlanes.forEach((pl, k) => pl.copy(lp[k]).applyMatrix4(cm.matrixWorld));
    }
    // turn
    const T = this.turn;
    if (T && !T.dragging && T.target != null) {
      T.t += dt;
      const u = clamp(T.t / T.dur);
      T.p = T.p0 + (T.target - T.p0) * easeIO(u);
      this.applyTurn();
      if (u >= 1) { if (T.target === 1) this.completeTurn(); else { this.setSpread(this.spread); } }
    }
    // chained goto
    if (!this.turn && this.gotoTarget != null && this.cover === 1) {
      if (this.gotoTarget > this.spread) this.next(this.gotoFast ? 0.22 : 0.6);
      else if (this.gotoTarget < this.spread) this.prev(this.gotoFast ? 0.22 : 0.6);
      else this.gotoTarget = null;
    }
  }

  // ------------------------------------------------------------ picking
  // returns { side:'L'|'R', u, v (0 top), x (OB metres) } or null
  pick(raycaster) {
    if (this.cover < 0.999 || this.turn) return null;
    const meshes = [this.pileR.mesh, this.pileL.mesh];
    const hits = raycaster.intersectObjects(meshes, false);
    for (const h of hits) {
      if (h.face && h.face.materialIndex === 0 && h.uv) {
        const side = h.object === this.pileR.mesh ? 'R' : 'L';
        return { side, u: h.uv.x, v: 1 - h.uv.y, point: h.point };
      }
    }
    return null;
  }
  linkAt(hit) {
    if (!hit) return null;
    const pg = this.page(this.spread, hit.side);
    if (!pg || !pg.links) return null;
    return pg.links.find(l => hit.u >= l.x && hit.u <= l.x + l.w && hit.v >= l.y && hit.v <= l.y + l.h) || null;
  }
  videoAt(hit) { const pg = hit && this.page(this.spread, hit.side); const v = pg && pg.video; return v && hit.u >= v.x && hit.u <= v.x + v.w && hit.v >= v.y && hit.v <= v.y + v.h ? v : null; }
  // x on the page plane (OB metres) for a ray, used to drag a leaf
  planeX(raycaster) {
    const inv = new THREE.Matrix4().copy(this.ob.matrixWorld).invert();
    const o = raycaster.ray.origin.clone().applyMatrix4(inv), d = raycaster.ray.direction.clone().transformDirection(inv);
    const zPlane = this.z0 + (this.thR(this.spread) + this.thL(this.spread)) / 2;
    if (Math.abs(d.z) < 1e-6) return 0;
    const t = (zPlane - o.z) / d.z;
    return o.x + d.x * t;
  }

  // ------------------------------------------------------------ video on the right page (green book)
  syncVideo() {
    const pg = this.page(this.spread, 'R');
    const v = pg && pg.video;
    if (!v || this.cover < 0.999 || this.turn) { this.hideVideo(); return; }
    if (!this.videoEl) {
      const el = document.createElement('video');
      el.muted = true; el.loop = true; el.playsInline = true; el.setAttribute('playsinline', ''); el.preload = 'none'; el.crossOrigin = 'anonymous';
      this.videoEl = el; this.videoTex = new THREE.VideoTexture(el); this.videoTex.colorSpace = THREE.SRGBColorSpace;
      this.videoMesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({ map: this.videoTex, toneMapped: false }));
      this.videoMesh.frustumCulled = false; this.ob.add(this.videoMesh);
    }
    const src = v.src;
    if (this.videoSrc !== src) { this.videoSrc = src; this.videoEl.src = src; this.videoEl.load(); }
    const W = this.W, H = this.H;
    const w = v.w * W, h = v.h * H;
    this.videoMesh.scale.set(w, h, 1);
    const z = this.z0 + Z_G + this.pileR.zs[NU] + 0.0009;        // flat part of the right page
    this.videoMesh.position.set(v.x * W + w / 2, H / 2 - (v.y * H + h / 2), z);
    this.videoMesh.visible = true;
    this.videoEl.play().catch(() => {});
    this.hooks.video && this.hooks.video(this.videoEl, true);
  }
  hideVideo() {
    if (this.videoMesh) this.videoMesh.visible = false;
    if (this.videoEl) { this.videoEl.pause(); if (!this.videoEl.muted) { this.videoEl.muted = true; this.hooks.video && this.hooks.video(this.videoEl, false); } }
  }
  toggleVideoSound() {
    if (!this.videoEl) return;
    this.videoEl.muted = !this.videoEl.muted;
    this.videoEl.play().catch(() => {});
    this.hooks.video && this.hooks.video(this.videoEl, !this.videoEl.muted);
  }

  setBoost(k) { this.boost = k; this.refreshMaps(); }

  dispose() {
    this.hideVideo();
    for (const t of this.texCache.values()) t.dispose();
    this.texCache.clear();
    if (this.videoEl) { this.videoEl.removeAttribute('src'); this.videoEl.load(); }
    if (this.videoTex) this.videoTex.dispose();
    [this.pileR.geo, this.pileL.geo, this.leaf.gF, this.leaf.gB].forEach(g => g.dispose());
    this.pageMats.forEach(m => m.dispose()); this.edgeTex.dispose();
    this.planes.forEach(cm => (Array.isArray(cm.material) ? cm.material : [cm.material]).forEach(m => m.dispose()));
  }
}
