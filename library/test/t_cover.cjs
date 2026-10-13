const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const URL = process.argv[2], KEY = process.argv[3] || 'blue', PFX = process.argv[4] || 'web_cov';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1280, height: 800 } })).newPage();
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 400)));
  await p.goto(URL, { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 60000 });
  await p.waitForTimeout(800);
  const r = await p.evaluate(k => { const S = window.__lib.S; const out = []; for (let y = 300; y < 650; y += 30) for (let x = 400; x < 1300; x += 8) if (S.pickBook(x, y) === k) out.push({ x, y }); return out[Math.floor(out.length / 2)]; }, KEY);
  await p.mouse.click(r.x, r.y);
  await p.waitForFunction(() => document.body.dataset.state === 'reading', null, { timeout: 120000 });
  await p.waitForTimeout(500);
  await p.evaluate(() => { window.__lib.S.stop(); const ob = window.__lib.flow.state.ob; ob.open(false); });
  // step the cover shut
  for (let i = 0; i < 10; i++) {
    await p.evaluate(() => { const ob = window.__lib.flow.state.ob; ob.update(0.125); window.__lib.S.renderOnce(); });
    if (i >= 8) console.log(i, await p.evaluate(() => { const ob = window.__lib.flow.state.ob, sh = ob.shell; return JSON.stringify({ cover: ob.cover, target: ob.coverTarget, matType: sh.material.type, matVisible: sh.material.visible, shVisible: sh.visible, rootVisible: ob.root.visible, closedMat: ob.closedMat && ob.closedMat.type, hidden: sh.material === ob.hiddenMat, pages: ob.pagesMesh && ob.pagesMesh.visible, parentVis: sh.parent.visible }); }));
    await p.screenshot({ path: OUT + `${PFX}_${String(i).padStart(2, '0')}.png` });
  }
  await p.evaluate(() => { window.__lib.S.renderOnce(); window.__lib.S.renderOnce(); });
  await p.screenshot({ path: OUT + `${PFX}_final.png` });
  console.log(await p.evaluate(() => { const S = window.__lib.S, ob = window.__lib.flow.state.ob; const THREE = S.THREE; const bb = new THREE.Box3().setFromObject(ob.shell); const c = bb.getCenter(new THREE.Vector3()).project(S.camera); return JSON.stringify({ center: c.toArray(), mat: ob.shell.material.color.getHexString(), emissive: ob.shell.material.emissive && ob.shell.material.emissive.getHexString(), lightI: S.fireLight.intensity, bookLight: S.bookLight.intensity }); }));
  const probe = await p.evaluate(() => { const S = window.__lib.S, ob = window.__lib.flow.state.ob, T = S.THREE; const out = {}; const sh = ob.shell; sh.material = new T.MeshBasicMaterial({ color: 0xff0000 }); S.renderOnce(); out.basicVisible = true; out.geo = { count: sh.geometry.attributes.position.count, bs: sh.geometry.boundingSphere && sh.geometry.boundingSphere.radius, culled: sh.frustumCulled, layers: sh.layers.mask, parent: sh.parent && sh.parent.name, wp: sh.getWorldPosition(new T.Vector3()).toArray(), scale: sh.getWorldScale(new T.Vector3()).toArray() }; return JSON.stringify(out); });
  console.log(probe);
  await p.screenshot({ path: OUT + `${PFX}_red.png` });
  await b.close();
})();
