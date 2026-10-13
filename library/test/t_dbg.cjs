const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const URL = process.argv[2], KEY = process.argv[3] || 'blue';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 400)));
  await p.goto(URL, { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 60000 });
  await p.waitForTimeout(1000);
  const r = await p.evaluate(k => { const S = window.__lib.S; const out = []; for (let y = 300; y < 650; y += 30) for (let x = 400; x < 1300; x += 8) if (S.pickBook(x, y) === k) out.push({ x, y }); return out[Math.floor(out.length / 2)]; }, KEY);
  await p.mouse.click(r.x, r.y);
  await p.waitForFunction(() => document.body.dataset.state === 'presenting', null, { timeout: 90000 });
  for (let i = 0; i < 12; i++) {
    const d = await p.evaluate(() => {
      const S = window.__lib.S, f = window.__lib.flow, b = f.state.book; const THREE = S.THREE;
      const wp = new THREE.Vector3(); b.node.getWorldPosition(wp);
      const sp = wp.clone().project(S.camera);
      return { st: document.body.dataset.state, book: wp.toArray().map(v => +v.toFixed(3)), screen: [sp.x.toFixed(2), sp.y.toFixed(2), sp.z.toFixed(3)], cam: S.camera.position.toArray().map(v => +v.toFixed(3)), fov: +S.camera.fov.toFixed(1), shift: S.view.shiftY.toFixed(3), shellMat: b.shell.material.type + (b.shell.material.visible === false ? '(hidden)' : ''), cover: f.state.ob && f.state.ob.cover };
    });
    console.log(JSON.stringify(d));
    await p.waitForTimeout(700);
  }
  await b.close();
})();
