const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const URL = 'http://localhost:8899/index.html?assets=library/test/standin/';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 400)));
  await p.goto(URL, { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 60000 });
  await p.waitForTimeout(1000);
  const r = await p.evaluate(k => { const S = window.__lib.S; const out = []; for (let y = 300; y < 650; y += 30) for (let x = 400; x < 1300; x += 8) if (S.pickBook(x, y) === k) out.push({ x, y }); return out[Math.floor(out.length / 2)]; }, 'blue');
  await p.mouse.click(r.x, r.y);
  await p.waitForFunction(() => document.body.dataset.state === 'reading', null, { timeout: 90000 });
  await p.waitForTimeout(1500);
  const info = await p.evaluate(() => { const ob = window.__lib.flow.state.ob; const c = window.__lib.S.camera; const v = new window.__lib.S.THREE.Vector3(0, 0, 0); ob.ob.localToWorld(v); v.project(c); const a = new window.__lib.S.THREE.Vector3(ob.W, 0, 0); ob.ob.localToWorld(a); a.project(c); const l = new window.__lib.S.THREE.Vector3(-ob.W, 0, 0); ob.ob.localToWorld(l); l.project(c); return { spine: (v.x + 1) / 2 * innerWidth, right: (a.x + 1) / 2 * innerWidth, left: (l.x + 1) / 2 * innerWidth, y: (1 - v.y) / 2 * innerHeight }; });
  console.log('screen x of spine / +W / -W', info);
  await p.mouse.move(info.right - 60, info.y); await p.mouse.down();
  for (let i = 1; i <= 12; i++) {
    const x = info.right - 60 - i * ((info.right - info.left - 120) / 12);
    await p.mouse.move(x, info.y); await p.waitForTimeout(120);
    console.log('x', Math.round(x), 'p', await p.evaluate(() => { const t = window.__lib.flow.state.ob.turn; return t ? t.p.toFixed(2) : null; }));
  }
  await p.mouse.up(); await p.waitForTimeout(2500);
  console.log('spread', await p.evaluate(() => window.__lib.flow.state.ob.spread));
  await b.close();
})();
