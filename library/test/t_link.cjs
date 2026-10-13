const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  p.on('console', m => { if (['error'].includes(m.type()) && !/404/.test(m.text())) console.log('[console]', m.text().slice(0, 200)); });
  await p.goto('http://localhost:8899/index.html?assets=library/test/standin_new/', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.waitForTimeout(800);
  await p.keyboard.press('Tab'); // noop
  const r = await p.evaluate(() => { const S = window.__lib.S; const out = []; for (let y = 300; y < 650; y += 30) for (let x = 400; x < 1300; x += 8) if (S.pickBook(x, y) === 'blue') out.push({ x, y }); return out[Math.floor(out.length / 2)]; });
  await p.mouse.click(r.x, r.y);
  await p.waitForFunction(() => document.body.dataset.state === 'reading', null, { timeout: 90000 });
  await p.waitForTimeout(500);
  await p.evaluate(() => window.__lib.flow.state.ob.setSpread(1));      // Wave3 spread: live link on the left page
  await p.waitForTimeout(800);
  const pos = await p.evaluate(() => {
    const S = window.__lib.S, ob = window.__lib.flow.state.ob, T = S.THREE;
    const pg = ob.page(ob.spread, 'L'); const l = pg.links[0];
    // left pile: u runs 0..1 over x -W..0
    const x = (l.x + l.w / 2 - 1) * ob.W, y = ob.H / 2 - (l.y + l.h / 2) * ob.H, z = ob.z0 + ob.thL(ob.spread) + 0.014;
    const v = new T.Vector3(x, y, z); ob.ob.localToWorld(v); v.project(S.camera);
    return { x: (v.x + 1) / 2 * innerWidth, y: (1 - v.y) / 2 * innerHeight, href: l.href };
  });
  console.log('link at', pos);
  await p.mouse.move(pos.x - 4, pos.y); await p.mouse.move(pos.x, pos.y); await p.waitForTimeout(300);
  console.log('cursor', await p.evaluate(() => document.getElementById('gl').style.cursor));
  await p.screenshot({ path: OUT + 'web_link_hover.png' });
  const popup = ctx.waitForEvent('page', { timeout: 5000 }).catch(() => null);
  await p.mouse.click(pos.x, pos.y);
  const pop = await popup; console.log('popup url', pop && pop.url());
  await b.close();
})();
