// The story of a click: grab clip -> present -> open (3D page turns) -> read -> close -> put back.
// States: idle (books clickable) | busy (a clip or a camera move is running, clicks ignored) | reading.
import * as THREE from 'three';
import { OpenBook } from './book3d.js';
import { BookUI } from './bookui.js';
import * as sound from './audio.js';

const SPEC = {                                    // closed book sizes (Blender spec), used to check the exported meshes
  blue: { t: 0.068, h: 0.297, d: 0.205, data: 'code', title: 'Code & Automation' },
  green: { t: 0.060, h: 0.285, d: 0.200, data: 'moving', title: 'Moving Pictures' },
  red: { t: 0.074, h: 0.305, d: 0.205, data: 'untold', title: 'Untold Chapters' },
};
const easeIO = t => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
const easeOut = t => 1 - Math.pow(1 - t, 3);
const FPS = 24;
const FWD_SPEED = Math.max(0.5, Math.min(3, +new URLSearchParams(location.search).get('speed') || 1));   // grab clip speed (1 = the clip as animated)

export function createFlow({ S, base, ui }) {
  const { camera, camState, view, par, mixer, actions, info, books, hooks } = S;
  const state = { name: 'idle', book: null, key: null, ob: null, bookUI: null };
  let manifest = null;
  const tweens = [];
  const tween = (dur, fn, done) => tweens.push({ t: 0, dur, fn, done });
  let player = null;                              // manual clip playback
  if (S.handRig) S.handRig.visible = false;       // the sleeve touches the frame edge at 16:9: hidden until a clip runs

  // ---------------------------------------------------------------- frame hook: tweens + clip stepping + open book
  hooks.frame.push((dt) => {
    for (let i = tweens.length - 1; i >= 0; i--) {
      const T = tweens[i]; T.t += dt; const u = Math.min(1, T.t / T.dur);
      T.fn(u);
      if (u >= 1) { tweens.splice(i, 1); T.done && T.done(); }
    }
    if (player) stepPlayer(dt);
    if (state.ob) state.ob.update(dt);
  });

  // ---------------------------------------------------------------- clip player (manual time so events are exact)
  function setTime(action, t) { action.time = Math.max(0, Math.min(action.getClip().duration, t)); mixer.update(0); }
  // the clip runs to its end frame (red keeps settling after the book is in hand), and the put-back starts from that same pose
  const stopTime = (inf, action) => Math.min((inf.end - 1) / FPS, action.getClip().duration);
  function playForward(key, done) {
    const inf = info[key]; const action = actions[inf.name];
    if (!action) { done && done(); return; }
    action.reset(); action.setLoop(THREE.LoopOnce, 1); action.clampWhenFinished = true; action.enabled = true; action.play(); action.paused = true;
    player = { dir: 1, action, t: 0, te: stopTime(inf, action), inf, fired: {}, done, key, speed: FWD_SPEED };
    setTime(action, 0);
  }
  function playReverse(key, done) {
    const inf = info[key]; const action = actions[inf.name];
    if (!action) { done && done(); return; }
    action.enabled = true; action.play(); action.paused = true;
    const te = stopTime(inf, action);
    player = { dir: -1, action, t: te, te, t78: 77 / FPS, t56: 55 / FPS, seg: 0, inf, done, key, speed: 2.5, fired: {} };
    setTime(action, te); sound.woosh();
  }
  function stepPlayer(dt) {
    const P = player, f = () => P.t * FPS + 1;
    if (P.dir > 0) {
      P.t = Math.min(P.te, P.t + dt * P.speed); setTime(P.action, P.t);
      if (!P.fired.woosh && f() >= (P.inf.woosh || P.inf.grip + 6)) { P.fired.woosh = 1; sound.woosh(); }
      if (P.inf.landing != null && !P.fired.thud && f() >= P.inf.landing) { P.fired.thud = 1; sound.thud(); }
      if (P.t >= P.te - 1e-6) { player = null; const d = P.done; d && d(); }
    } else {
      P.t -= dt * P.speed;
      if (P.seg === 0 && P.t <= P.t78) { P.seg = 1; P.t = P.t56; }
      if (P.t <= 0) {
        P.t = 0; setTime(P.action, 0); player = null;
        P.action.stop(); sound.thud();
        const d = P.done; d && d(); return;
      }
      setTime(P.action, P.t);
    }
  }

  // ---------------------------------------------------------------- helpers: poses
  const V = () => new THREE.Vector3(), Qt = () => new THREE.Quaternion();
  function obFrame(b) {                           // OB origin/orientation in the shell mesh frame
    const f = b.ob.frame, d = SPEC[b.key];
    return { local: new THREE.Matrix4().compose(new THREE.Vector3(f.cx, f.minY + d.h / 2, f.spineZ), new THREE.Quaternion().setFromEuler(new THREE.Euler(0, Math.PI / 2, 0)), new THREE.Vector3(1, 1, 1)) };
  }
  function heldWorldOb(b) {                       // world matrix of the OB frame with the book where it is now
    b.shell.updateWorldMatrix(true, false);
    return new THREE.Matrix4().multiplyMatrices(b.shell.matrixWorld, obFrame(b).local);
  }
  function setNodeWorld(node, m) {
    node.parent && node.parent.updateWorldMatrix(true, false);
    const local = node.parent ? new THREE.Matrix4().copy(node.parent.matrixWorld).invert().multiply(m) : m;
    local.decompose(node.position, node.quaternion, node.scale);
  }

  // ---------------------------------------------------------------- opening the book object
  async function ensureManifest() {
    if (!manifest) manifest = await (await fetch(base + 'manifest.json')).json();
    return manifest;
  }
  async function makeOpenBook(key) {
    const b = books[key], d = SPEC[key];
    const mf = await ensureManifest();
    const data = mf.books[d.data];
    const ob = new OpenBook({
      dims: { t: d.t, h: d.h, d: d.d }, data, baseUrl: base, anisotropy: Math.min(8, S.renderer.capabilities.getMaxAnisotropy()),
      shell: b.shell, pagesMesh: b.pages, parent: b.shell || b.node,
      hooks: {
        paper: sp => sound.paper(sp),
        spread: (i, sp) => ui.onSpread(i, data.spreads.length, sp),
        video: (el, on) => { sound.duck(on && !el.muted); ui.onVideo(!el.muted); },
      },
    });
    ob.setBoost(1);
    b.ob = ob;
    return ob;
  }

  // ---------------------------------------------------------------- the flow
  async function openBook(key) {
    if (state.name !== 'idle' || !books[key] || !info[key].has) return;
    state.name = 'busy'; state.key = key; state.book = books[key]; ui.opener = key;
    ui.setState('grabbing', SPEC[key].title);
    if (S.handRig) S.handRig.visible = true;
    const prep = makeOpenBook(key);                   // pages start loading while the hand moves
    sound.tick();
    playForward(key, async () => {
      try { const ob = await prep; state.ob = ob; present(ob); }
      catch (err) {                                 // pages would not load: put the book straight back
        console.error('[library] could not open the book', err);
        playReverse(key, () => { if (S.handRig) S.handRig.visible = false; state.name = 'idle'; state.key = null; state.book = null; ui.setState('idle'); });
      }
    });
  }

  function present(ob) {
    const b = state.book, d = SPEC[state.key];
    const startOb = heldWorldOb(b);
    // target: book floats where it is, faces the camera; the camera dollies in along the ray from the book to the hero camera
    const T0 = new THREE.Vector3().setFromMatrixPosition(startOb);
    const back = camState.pos.clone().sub(T0); back.y = 0; back.normalize();
    const aspect = S.camera.aspect, fovR = 30;
    const th = Math.tan(THREE.MathUtils.degToRad(fovR) / 2);
    const D = Math.max(0.5 / (aspect * 2 * th), 0.42 / (2 * th));
    const camPos = T0.clone().addScaledVector(back, D); camPos.y += D * 0.1;
    const target = T0.clone(); target.y += 0.012;
    const camQuat = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().lookAt(camPos, target, new THREE.Vector3(0, 1, 0)));
    // book orientation: OB axes = camera axes
    const obTargetM = new THREE.Matrix4().compose(T0, camQuat, new THREE.Vector3(1, 1, 1));
    const shellNow = new THREE.Matrix4().copy(b.shell.matrixWorld);
    const shellTarget = obTargetM.clone().multiply(obFrame(b).local.clone().invert());
    const delta = shellTarget.clone().multiply(shellNow.clone().invert());
    const nodeNow = new THREE.Matrix4().copy(b.node.matrixWorld);
    const nodeTarget = delta.clone().multiply(nodeNow);
    const p0 = new THREE.Vector3(), q0 = new THREE.Quaternion(), s0 = new THREE.Vector3(); nodeNow.decompose(p0, q0, s0);
    const p1 = new THREE.Vector3(), q1 = new THREE.Quaternion(), s1 = new THREE.Vector3(); nodeTarget.decompose(p1, q1, s1);
    state.held = { p: p0, q: q0 };
    const cam0 = { pos: camState.pos.clone(), quat: camState.quat.clone(), fov: camState.fov, shift: view.shiftY, par: par.amount };
    state.cam0 = cam0;
    // a dark veil just behind the book dims the shelf but not the book (depth test keeps the book in front)
    const veil = new THREE.Mesh(new THREE.PlaneGeometry(8, 5), new THREE.MeshBasicMaterial({ color: 0x050302, transparent: true, opacity: 0, depthWrite: false }));
    veil.quaternion.copy(camQuat); veil.position.copy(target).addScaledVector(new THREE.Vector3(0, 0, -1).applyQuaternion(camQuat), 0.07); veil.renderOrder = 3;
    S.scene.add(veil); state.veil = veil;
    S.bookLight.color.set(0xfff0dc);
    const hand = S.handRig; fadeHand(hand, false, 0.6);
    ui.setState('presenting', SPEC[state.key].title);
    const m = new THREE.Matrix4();
    tween(1.5, u => {
      const e = easeIO(u);
      m.compose(p0.clone().lerp(p1, e), q0.clone().slerp(q1, e), s0); setNodeWorld(b.node, m);
      camState.pos.copy(cam0.pos).lerp(camPos, e); camState.quat.copy(cam0.quat).slerp(camQuat, e);
      camState.fov = cam0.fov + (fovR - cam0.fov) * e; view.shiftY = cam0.shift * (1 - e); par.amount = cam0.par * (1 - 0.65 * e);
      camState.focus = camState.pos.distanceTo(target);
      S.bookLight.intensity = 1.6 * e; veil.material.opacity = 0.62 * e;
      ui.shade(e);
    }, () => {
      ob.open(true); ui.setState('opening', SPEC[state.key].title);
      const tick = () => { if (ob.cover === 1) { startReading(ob); } else requestAnimationFrame(tick); };
      tick();
    });
    S.bookLight.position.copy(camPos).add(new THREE.Vector3(-0.25, 0.22, 0.05));
    camState.focus = camPos.distanceTo(target);
  }

  function startReading(ob) {
    state.name = 'reading';
    const canvas = S.renderer.domElement;
    state.bookUI = new BookUI({ canvas, getCamera: () => S.camera, book: ob, onClose: closeBook, onLink: l => ui.openLink(l) });
    state.bookUI.attach();
    ui.setState('reading', SPEC[state.key].title);
    ui.bindBook(ob);
  }

  function closeBook() {
    if (state.name !== 'reading') return;
    state.name = 'busy';
    const ob = state.ob, b = state.book;
    state.bookUI && state.bookUI.detach(); state.bookUI = null;
    ui.setState('closing', SPEC[state.key].title);
    ob.goto(0, true);
    const wait = () => {
      if (ob.isBusy()) { requestAnimationFrame(wait); return; }
      ob.open(false);
      const cover = () => {
        if (ob.cover > 0) { requestAnimationFrame(cover); return; }
        putBack();
      };
      cover();
    };
    wait();
  }

  function putBack() {
    const b = state.book, key = state.key;
    const cam1 = { pos: camState.pos.clone(), quat: camState.quat.clone(), fov: camState.fov, shift: view.shiftY, par: par.amount };
    const target0 = state.cam0, held = state.held;
    const m = new THREE.Matrix4(), p1 = new THREE.Vector3(), q1 = new THREE.Quaternion(), s1 = new THREE.Vector3();
    b.node.updateWorldMatrix(true, false); b.node.matrixWorld.decompose(p1, q1, s1);
    fadeHand(S.handRig, true, 0.7);
    tween(1.2, u => {
      const e = easeIO(u);
      m.compose(p1.clone().lerp(held.p, e), q1.clone().slerp(held.q, e), s1); setNodeWorld(b.node, m);
      camState.pos.copy(cam1.pos).lerp(target0.pos, e); camState.quat.copy(cam1.quat).slerp(target0.quat, e);
      camState.fov = cam1.fov + (target0.fov - cam1.fov) * e; view.shiftY = cam1.shift + (target0.shift - cam1.shift) * e; par.amount = cam1.par + (target0.par - cam1.par) * e;
      camState.focus = undefined; S.bookLight.intensity = 1.6 * (1 - e); if (state.veil) state.veil.material.opacity = 0.62 * (1 - e);
      ui.shade(1 - e);
    }, () => {
      camState.focus = undefined;
      if (state.veil) { S.scene.remove(state.veil); state.veil.geometry.dispose(); state.veil.material.dispose(); state.veil = null; }
      ui.setState('returning', SPEC[state.key].title);
      playReverse(key, () => {
        b.ob && b.ob.dispose && b.ob.dispose();
        if (b.ob) { b.ob.root.parent && b.ob.root.parent.remove(b.ob.root); b.ob = null; }
        if (S.handRig) S.handRig.visible = false;
        state.ob = null; state.name = 'idle'; state.key = null; state.book = null;
        ui.setState('idle');
      });
    });
  }

  // the hand material fades in and out; it is hidden when fully transparent
  function fadeHand(rig, show, dur) {
    const mats = new Set();
    rig.traverse(o => { if (o.isMesh) (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => mats.add(m)); });
    mats.forEach(m => { m.userData.wasTransparent = m.userData.wasTransparent ?? m.transparent; m.transparent = true; });
    rig.visible = true;
    const from = show ? 0 : 1;
    tween(dur, u => { const a = from + ((show ? 1 : 0) - from) * u; mats.forEach(m => { m.opacity = a; }); }, () => {
      if (!show) rig.visible = false; else mats.forEach(m => { m.transparent = !!m.userData.wasTransparent; m.opacity = 1; });
    });
  }

  return { state, openBook, closeBook, prefetch: ensureManifest, SPEC };
}
