// The 3D library: GLB scene, hero camera (with the Blender lens shift), fire loop + flickering light, sparks,
// mouse parallax, book hover. Interaction/flow lives in flow.js.
import * as THREE from 'three';

const HERO_SHIFT_Y = -244.5 / 715;      // Blender lens shift of the hero shot (horizon 113 px below the top at 715 px)
const FOV_DEFAULT = (2 * Math.atan(12 / 63.6) * 180) / Math.PI;   // 24 mm sensor height, 63.6 mm lens
const BOOK_NODES = { red: 'Book3_Untold', blue: 'Book1_Code', green: 'Book2_Moving' };

async function fetchBuffer(url, onProgress) {
  const res = await fetch(url);
  if (!res.ok) throw new Error('GET ' + url + ' ' + res.status);
  const total = +res.headers.get('content-length') || 0;
  if (!res.body || !total) { const b = await res.arrayBuffer(); onProgress && onProgress(1); return b; }
  const reader = res.body.getReader(); const chunks = []; let got = 0;
  for (;;) { const { done, value } = await reader.read(); if (done) break; chunks.push(value); got += value.length; onProgress && onProgress(got / total); }
  const out = new Uint8Array(got); let o = 0; for (const c of chunks) { out.set(c, o); o += c.length; }
  return out.buffer;
}
const getJson = async url => { try { const r = await fetch(url); return r.ok ? await r.json() : null; } catch (e) { return null; } };

export async function createScene({ canvas, base, onProgress }) {
  const [{ GLTFLoader }, { DRACOLoader }, { KTX2Loader }, { MeshoptDecoder }, { RoomEnvironment }] = await Promise.all([
    import('three/addons/loaders/GLTFLoader.js'), import('three/addons/loaders/DRACOLoader.js'),
    import('three/addons/loaders/KTX2Loader.js'), import('three/addons/libs/meshopt_decoder.module.js'),
    import('three/addons/environments/RoomEnvironment.js'),
  ]);
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.localClippingEnabled = true;
  renderer.setClearColor(0x0b0805, 1);

  const loaderTotal = { glb: 0 };
  const progress = p => onProgress && onProgress(p);
  const draco = new DRACOLoader().setDecoderPath('https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/draco/gltf/');
  const ktx2 = new KTX2Loader().setTranscoderPath('https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/libs/basis/').detectSupport(renderer);
  const gltfLoader = new GLTFLoader().setDRACOLoader(draco).setKTX2Loader(ktx2).setMeshoptDecoder(MeshoptDecoder);

  const [buf, clipsInfo, lightRaw] = await Promise.all([
    fetchBuffer(base + 'scene.glb', p => progress(p * 0.9)),
    getJson(base + 'clips.json'), getJson(base + 'fire_light.json'),
  ]);
  const gltf = await new Promise((res, rej) => gltfLoader.parse(buf, base, res, rej));
  progress(0.95);
  const root = gltf.scene;
  const scene = new THREE.Scene(); scene.add(root);

  // ---- baked environment: the 'lit_*' materials already contain the lighting, so they are shown unlit
  const unlit = [];
  root.traverse(o => {
    if (!o.isMesh) return;
    const ms = Array.isArray(o.material) ? o.material : [o.material];
    const out = ms.map(m => {
      if (!/^lit_/i.test(m.name || '')) return m;
      const b = new THREE.MeshBasicMaterial({ map: m.map, color: 0xffffff, side: m.side, transparent: m.transparent, alphaTest: m.alphaTest, toneMapped: false, name: m.name });
      unlit.push(b); return b;
    });
    o.material = Array.isArray(o.material) ? out : out[0];
    if (o.isSkinnedMesh) o.frustumCulled = false;
  });

  // ---- skin: the Cycles hand is warmer and darker than three's default shading gives, and the sheen lobe turns it chalky-pink
  root.traverse(o => {
    if (!o.isMesh) return;
    (Array.isArray(o.material) ? o.material : [o.material]).forEach(m => {
      if (m.name === 'mat_skin') { m.color.setRGB(0.9, 0.84, 0.68); m.sheen = 0.2; m.roughness = 0.62; if (m.normalScale) m.normalScale.set(1.3, 1.3); }
      else if (m.name === 'mat_cuff') { m.sheen = 0.45; }
    });
  });

  // ---- named nodes
  const node = n => root.getObjectByName(n);
  const books = {};
  for (const [k, nm] of Object.entries(BOOK_NODES)) {
    const n = node(nm); if (!n) { console.warn('[library] missing node', nm); continue; }
    let shell = n.isMesh ? n : null;
    n.traverse(o => { if (!shell && o.isMesh && !/_pages$/i.test(o.name)) shell = o; });
    let pages = null; n.traverse(o => { if (o.isMesh && /_pages$/i.test(o.name)) pages = o; });
    const meshes = []; n.traverse(o => { if (o.isMesh) meshes.push(o); });
    books[k] = { key: k, name: nm, node: n, shell, pages, meshes, glow: 0, glowTarget: 0 };
    meshes.forEach(m => { m.userData.bookKey = k; });
  }
  const handRig = node('HandRig');
  const fireAnchor = node('FireAnchor'), fireCard = node('FireCard');

  // ---- contact shadows: soft blobs on the shelf under a book (and under the hand) while they are lifted or moving
  const blobTex = (() => {
    const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d');
    const gr = g.createRadialGradient(64, 64, 2, 64, 64, 62);
    gr.addColorStop(0, 'rgba(0,0,0,0.95)'); gr.addColorStop(0.45, 'rgba(0,0,0,0.5)'); gr.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
    return new THREE.CanvasTexture(c);
  })();
  root.updateMatrixWorld(true);
  const mkBlob = size => { const m = new THREE.Mesh(new THREE.PlaneGeometry(size, size), new THREE.MeshBasicMaterial({ map: blobTex, transparent: true, depthWrite: false, opacity: 0, toneMapped: false })); m.rotation.x = -Math.PI / 2; m.renderOrder = 4; m.visible = false; m.frustumCulled = false; scene.add(m); return m; };
  const shelfY = (books.blue || books.green || books.red) ? new THREE.Vector3().setFromMatrixPosition((books.blue || books.green || books.red).node.matrixWorld).y + 0.0015 : 0;
  for (const b of Object.values(books)) { b.restPos = new THREE.Vector3().setFromMatrixPosition(b.node.matrixWorld); b.blob = mkBlob(0.34); }
  const handBlob = mkBlob(0.5), _p = new THREE.Vector3(), _q = new THREE.Vector3();
  function updateBlobs() {
    for (const b of Object.values(books)) {
      b.node.updateWorldMatrix(true, false);
      b.node.getWorldPosition(_p);
      const moved = _p.distanceTo(b.restPos), lift = Math.max(0, _p.y - b.restPos.y);
      const a = THREE.MathUtils.smoothstep(moved, 0.004, 0.05) * (1 - THREE.MathUtils.smoothstep(lift, 0.05, 0.3)) * 0.6;
      b.blob.visible = a > 0.01; b.blob.material.opacity = a;
      _q.set(0, 0, -0.1); b.node.localToWorld(_q);                     // middle of the footprint
      b.blob.position.set(_q.x, shelfY, _q.z);
    }
    if (handRig && handRig.visible) {
      handRig.getWorldPosition(_p);
      const h = Math.max(0, _p.y - shelfY);
      handBlob.visible = true; handBlob.material.opacity = 0.32 * (1 - THREE.MathUtils.smoothstep(h, 0.1, 0.45));
      handBlob.position.set(_p.x, shelfY, _p.z - 0.04);
    } else handBlob.visible = false;
  }

  // ---- camera (hero): the GLB camera node gives pose + lens, the lens shift is applied here
  const camNode = node('Camera');
  const camera = new THREE.PerspectiveCamera(FOV_DEFAULT, 16 / 9, 0.05, 30);
  let fov0 = camNode && camNode.isPerspectiveCamera ? camNode.fov : FOV_DEFAULT;
  if (!(fov0 > 5 && fov0 < 80)) fov0 = FOV_DEFAULT;
  const hero = { pos: new THREE.Vector3(-0.75, 0.322, 1.0), quat: new THREE.Quaternion().setFromEuler(new THREE.Euler(0, -34 * Math.PI / 180, 0, 'YXZ')) };
  if (camNode) { root.updateMatrixWorld(true); camNode.getWorldPosition(hero.pos); camNode.getWorldQuaternion(hero.quat); }
  const view = { shiftY: HERO_SHIFT_Y, fovScale: 1 };       // animated by the flow
  const baseUpdate = THREE.PerspectiveCamera.prototype.updateProjectionMatrix;
  camera.updateProjectionMatrix = function () {
    baseUpdate.call(this);
    this.projectionMatrix.elements[9] = 2 * view.shiftY;
    this.projectionMatrixInverse.copy(this.projectionMatrix).invert();
  };
  const camState = { pos: hero.pos.clone(), quat: hero.quat.clone(), fov: fov0 };
  function fitFov(aspect) { return aspect > 16 / 9 ? 2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(camState.fov) / 2) * (16 / 9) / aspect) * 180 / Math.PI : camState.fov; }
  function resize() {
    const w = canvas.clientWidth || window.innerWidth, h = canvas.clientHeight || window.innerHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h; camera.fov = fitFov(camera.aspect); camera.updateProjectionMatrix();
  }

  // ---- light rig of the Cycles scene for the PBR parts (books, hand): warm key from front-left, a low warm kicker, a faint cool
  // fill from the right, a point light on the fire. The baked environment is shown unlit, so none of this touches it.
  scene.environment = (() => { const pm = new THREE.PMREMGenerator(renderer); const t = pm.fromScene(new RoomEnvironment(), 0.04).texture; pm.dispose(); return t; })();
  scene.environmentIntensity = 0.04;
  const dir = (col, k, x, y, z) => { const d = new THREE.DirectionalLight(col, k); d.position.set(x, z, -y); d.target.position.set(0.1, 0.12, 0); scene.add(d, d.target); return d; };
  const keyLight = dir(0xff7a2c, 2.6, -0.85, -0.65, 0.20), lowLight = dir(0xff5c18, 1.0, -0.55, -0.45, -0.20);
  const coolLight = dir(0x7399ff, 0.9, 0.95, -0.9, 0.75);
  const hemiLight = new THREE.HemisphereLight(0x302840, 0x180c06, 0.3); scene.add(hemiLight);
  // base levels, fitted so the three hero spines match poster.webp (mean colour inside each hotspot box); the fire flicker rides on top
  const rig = { key: 1.514, low: 1.245, cool: 0.1, pt: 2.568, hemi: 0.544 };
  keyLight.color.setRGB(1.2, 0.679, 0.296); hemiLight.color.setRGB(0.355, 0.129, 0.204);
  const fireLight = new THREE.PointLight(0xff8a3a, 2, 0, 2);
  const firePos = new THREE.Vector3(-0.55, 0.0, -0.3);
  if (fireAnchor) { root.updateMatrixWorld(true); fireAnchor.getWorldPosition(firePos); }
  fireLight.position.copy(firePos); scene.add(fireLight);
  const bookLight = new THREE.PointLight(0xffc896, 0, 3, 1.2);        // brought up while a book is open
  scene.add(bookLight);

  // ---- fire card: video on black, additive
  const fireVideo = document.createElement('video');
  fireVideo.muted = true; fireVideo.loop = true; fireVideo.playsInline = true; fireVideo.setAttribute('playsinline', '');
  fireVideo.crossOrigin = 'anonymous'; fireVideo.preload = 'auto';
  const webm = fireVideo.canPlayType('video/webm; codecs="vp9"') || fireVideo.canPlayType('video/webm');
  fireVideo.src = base + (webm ? 'fire_loop.webm' : 'fire_loop.mp4');
  const fireTex = new THREE.VideoTexture(fireVideo); fireTex.colorSpace = THREE.SRGBColorSpace;
  const fireMat = new THREE.ShaderMaterial({
    uniforms: { map: { value: fireTex }, gain: { value: 2.0 }, gamma: { value: 1.05 }, lo: { value: 0.03 }, hi: { value: 0.25 }, sx: { value: 1.35 }, sy: { value: 1.05 }, oy: { value: 0.08 }, top: { value: 0.2 } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false,
    vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
    fragmentShader: `uniform sampler2D map; uniform float gain, gamma, lo, hi, sx, sy, oy, top; varying vec2 vUv;
      void main() {
        // the loop's flames are wider than the hearth: sample a bigger area of the frame (flames scale down, anchored at the bottom)
        vec2 q = vec2(vUv.x, 1.0 - vUv.y);                    // glTF uv has v pointing down
        vec2 uv = vec2((q.x - 0.5) * sx + 0.5, (q.y - oy) * sy);
        float inside = step(0.0, uv.x) * step(uv.x, 1.0) * step(0.0, uv.y) * step(uv.y, 1.0);
        vec3 c = max(texture2D(map, uv).rgb, 0.0) * inside;
        // keep the bright core, drop the dim haze (it would read as a glowing slab over the bricks)
        float l = dot(c, vec3(0.3, 0.6, 0.1));
        c = pow(c, vec3(gamma)) * smoothstep(lo, hi, l) * gain;
        // feathered edges: the card is a rectangle, the flames are not
        float m = smoothstep(0.0, 0.16, q.x) * smoothstep(0.0, 0.14, 1.0 - q.x) * smoothstep(0.0, 0.06, q.y) * smoothstep(0.0, top, 1.0 - q.y);
        gl_FragColor = vec4(c * m, 1.0);
        #include <colorspace_fragment>
      }`,
  });
  if (fireCard) { fireCard.material = fireMat; fireCard.renderOrder = 5; fireCard.frustumCulled = false; fireCard.visible = true; }
  fireVideo.play().catch(() => {});
  let flicker = null, flickerFps = 24;
  if (lightRaw) {
    const arr = Array.isArray(lightRaw) ? lightRaw : lightRaw.brightness || lightRaw.intensity || lightRaw.values || lightRaw.light || lightRaw.mass;
    flickerFps = (!Array.isArray(lightRaw) && lightRaw.fps) || 24;
    if (Array.isArray(arr) && typeof arr[0] === 'number') {
      const mn = Math.min(...arr), mx = Math.max(...arr), span = mx - mn || 1;
      flicker = arr.map(v => (v - mn) / span);
    }
  }

  // ---- sparks
  const NS = 90;
  const sPos = new Float32Array(NS * 3), sLife = new Float32Array(NS), sSize = new Float32Array(NS), sVel = new Float32Array(NS * 3), sMax = new Float32Array(NS);
  const sGeo = new THREE.BufferGeometry();
  sGeo.setAttribute('position', new THREE.BufferAttribute(sPos, 3)); sGeo.setAttribute('life', new THREE.BufferAttribute(sLife, 1)); sGeo.setAttribute('size', new THREE.BufferAttribute(sSize, 1));
  const sMat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { scale: { value: 700 } },
    vertexShader: 'attribute float life; attribute float size; varying float vL; uniform float scale; void main(){ vL = life; vec4 mv = modelViewMatrix * vec4(position,1.0); gl_PointSize = size * scale / -mv.z; gl_Position = projectionMatrix * mv; }',
    fragmentShader: 'varying float vL; void main(){ vec2 c = gl_PointCoord - 0.5; float d = length(c); if (d > 0.5) discard; float a = smoothstep(0.5, 0.0, d) * vL; gl_FragColor = vec4(1.0, 0.55 + 0.3 * vL, 0.18, a); }',
  });
  const sparks = new THREE.Points(sGeo, sMat); sparks.frustumCulled = false; sparks.renderOrder = 6; scene.add(sparks);
  const reSpark = (i, spread) => {
    sPos[i * 3] = firePos.x + (Math.random() - 0.5) * 0.16; sPos[i * 3 + 1] = firePos.y + 0.02 + Math.random() * 0.06; sPos[i * 3 + 2] = firePos.z + (Math.random() - 0.5) * 0.08;
    sVel[i * 3] = (Math.random() - 0.5) * 0.05; sVel[i * 3 + 1] = 0.07 + Math.random() * 0.17; sVel[i * 3 + 2] = (Math.random() - 0.5) * 0.04;
    sMax[i] = 1.1 + Math.random() * 1.8; sLife[i] = spread ? Math.random() : 1; sSize[i] = 0.0026 + Math.random() * 0.0034;
    if (spread) { const t = Math.random() * sMax[i]; sPos[i * 3] += sVel[i * 3] * t; sPos[i * 3 + 1] += sVel[i * 3 + 1] * t; sLife[i] = 1 - t / sMax[i]; }
  };
  for (let i = 0; i < NS; i++) reSpark(i, true);

  // ---- clips
  const mixer = new THREE.AnimationMixer(root);
  const actions = {};
  for (const c of gltf.animations) actions[c.name] = mixer.clipAction(c);
  const info = {};
  const cj = (clipsInfo && clipsInfo.clips) || clipsInfo || {};
  for (const key of ['red', 'blue', 'green']) {
    const nm = 'grab_' + key, c = gltf.animations.find(a => a.name === nm), ci = cj[nm] || {};
    const durFrames = c ? Math.round(c.duration * 24) + 1 : 204;
    const pick = (...ks) => { for (const k of ks) if (ci[k] != null) return ci[k]; return null; };
    info[key] = {
      name: nm, has: !!c,
      end: pick('end_frame', 'end', 'endFrame') ?? durFrames,
      grip: pick('grip_frame', 'grip', 'gripFrame') ?? 132,
      woosh: pick('woosh_frame', 'wooshFrame'),
      ready: pick('book_in_hand_frame', 'ready', 'readyFrame'),
      landing: pick('red_landing_frame', 'landing', 'landFrame'),
    };
  }

  // ---- picking / hover
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  const pickables = Object.values(books).flatMap(b => b.meshes);
  function pickBook(clientX, clientY) {
    const r = canvas.getBoundingClientRect();
    ndc.set(((clientX - r.left) / r.width) * 2 - 1, -(((clientY - r.top) / r.height) * 2 - 1));
    ray.setFromCamera(ndc, camera);
    const hits = ray.intersectObjects(pickables, false);
    return hits.length ? hits[0].object.userData.bookKey : null;
  }
  // screen rect (0..1 of the canvas) of every book, for the keyboard-focus buttons
  const _v = new THREE.Vector3();
  function bookRect(key) {
    const b = books[key]; if (!b) return null;
    let x0 = 9, y0 = 9, x1 = -9, y1 = -9;
    const bb = new THREE.Box3().setFromObject(b.shell || b.node);
    for (let i = 0; i < 8; i++) {
      _v.set(i & 1 ? bb.max.x : bb.min.x, i & 2 ? bb.max.y : bb.min.y, i & 4 ? bb.max.z : bb.min.z).project(camera);
      x0 = Math.min(x0, _v.x); x1 = Math.max(x1, _v.x); y0 = Math.min(y0, _v.y); y1 = Math.max(y1, _v.y);
    }
    return { x: (x0 + 1) / 2, y: 1 - (y1 + 1) / 2, w: (x1 - x0) / 2, h: (y1 - y0) / 2 };
  }
  // baked materials: scale colour (basic) or emissive (standard) for the hover glow and the fire flutter
  const glowMats = new Map();
  for (const b of Object.values(books)) b.meshes.forEach(m => { const ms = Array.isArray(m.material) ? m.material : [m.material]; ms.forEach(mm => { if (!glowMats.has(mm)) glowMats.set(mm, { base: mm.color ? mm.color.clone() : null, owner: b }); }); });
  function applyGlow() {
    for (const [m, { base, owner }] of glowMats) {
      const g = owner.glow;
      if (m.isMeshBasicMaterial && base) m.color.copy(base).multiplyScalar(1 + g * 0.25);
      else if (m.emissive) { m.emissive.setRGB(0.05 * g, 0.026 * g, 0.008 * g); m.emissiveIntensity = 1; }
    }
  }
  // ---- parallax (a few cm, under 2 degrees)
  const par = { x: 0, y: 0, tx: 0, ty: 0, on: true, amount: 1 };
  const focusDist = 1.15;
  window.addEventListener('pointermove', e => { par.tx = (e.clientX / window.innerWidth) * 2 - 1; par.ty = (e.clientY / window.innerHeight) * 2 - 1; }, { passive: true });
  function placeCamera() {
    const k = par.amount;
    const right = new THREE.Vector3(1, 0, 0).applyQuaternion(camState.quat), up = new THREE.Vector3(0, 1, 0);
    const pos = camState.pos.clone().addScaledVector(right, par.x * 0.035 * k).addScaledVector(up, -par.y * 0.02 * k);
    camera.position.copy(pos);
    // keep aiming at the point the unshifted camera looks at, so rotation stays under ~2 degrees
    const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(camState.quat);
    const focus = camState.pos.clone().addScaledVector(fwd, camState.focus || focusDist);
    camera.quaternion.setFromRotationMatrix(new THREE.Matrix4().lookAt(pos, focus, up));
  }

  // ---- idle pose: HandRig is off screen at frame 1 of any clip; leave the nodes as exported
  const hooks = { frame: [] };
  let t0 = performance.now() / 1000, lastT = t0, running = false;
  function frame(nowMs) {
    const now = nowMs / 1000, dt = Math.min(0.1, now - lastT); lastT = now;
    par.x += (par.tx - par.x) * Math.min(1, dt * 2.2); par.y += (par.ty - par.y) * Math.min(1, dt * 2.2);
    placeCamera();
    if (Math.abs(camera.fov - fitFov(camera.aspect)) > 1e-3) camera.fov = fitFov(camera.aspect);
    camera.updateProjectionMatrix();
    // fire: light follows the loop's brightness curve
    const vt = fireVideo.currentTime || (now % 3.2);
    let f = 0.5 + 0.3 * Math.sin(now * 9.1) * Math.sin(now * 5.3) + 0.2 * Math.sin(now * 17.0);
    if (flicker) f = flicker[Math.floor(vt * flickerFps) % flicker.length];
    if (rig.freeze) f = 0.5;
    fireLight.intensity = rig.pt * (0.7 + 0.6 * f); keyLight.intensity = rig.key * (0.88 + 0.24 * f); lowLight.intensity = rig.low * (0.8 + 0.4 * f); coolLight.intensity = rig.cool; hemiLight.intensity = rig.hemi;
    const gain = 0.96 + 0.08 * f; for (const m of unlit) m.color.setScalar(gain);
    for (const b of Object.values(books)) { b.glow += (b.glowTarget - b.glow) * Math.min(1, dt * 9); }
    applyGlow();
    // sparks
    for (let i = 0; i < NS; i++) {
      sLife[i] -= dt / sMax[i];
      if (sLife[i] <= 0) { reSpark(i, false); continue; }
      sVel[i * 3] += Math.sin(now * 2 + i) * 0.02 * dt;
      sPos[i * 3] += sVel[i * 3] * dt; sPos[i * 3 + 1] += sVel[i * 3 + 1] * dt; sPos[i * 3 + 2] += sVel[i * 3 + 2] * dt;
    }
    sGeo.attributes.position.needsUpdate = true; sGeo.attributes.life.needsUpdate = true; sGeo.attributes.size.needsUpdate = true;
    sMat.uniforms.scale.value = renderer.domElement.height / 2 / Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2);
    updateBlobs();
    for (const h of hooks.frame) h(dt, now);
    renderer.render(scene, camera);
  }
  function start() { if (running) return; running = true; lastT = performance.now() / 1000; renderer.setAnimationLoop(frame); }
  function stop() { running = false; renderer.setAnimationLoop(null); }
  document.addEventListener('visibilitychange', () => { if (document.hidden) { fireVideo.pause(); } else { fireVideo.play().catch(() => {}); lastT = performance.now() / 1000; } });
  window.addEventListener('resize', resize);
  resize();
  progress(1);

  return {
    THREE, renderer, scene, camera, root, gltf, books, handRig, fireAnchor, fireLight, bookLight, mixer, actions, info,
    camState, hero, view, par, hooks, fov0, rig, fireMat, lights: { keyLight, lowLight, coolLight, hemiLight }, resize, start, stop, pickBook, bookRect, fitFov,
    renderOnce() { placeCamera(); camera.updateProjectionMatrix(); renderer.render(scene, camera); },
    dispose() { stop(); renderer.dispose(); },
  };
}
