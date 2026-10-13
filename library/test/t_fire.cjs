const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const variants = JSON.parse(process.argv[2]);
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1600, height: 900 } })).newPage();
  await p.goto('http://localhost:8899/index.html', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.addStyleTag({ content: '.bar,.intro,.hots,#grain,#shade{display:none!important}' });
  await p.evaluate(() => { const S = window.__lib.S; S.par.tx = S.par.ty = S.par.x = S.par.y = 0; });
  let i = 0;
  for (const v of variants) {
    await p.evaluate(v => { const u = window.__lib.S.fireMat.uniforms; for (const k in v) u[k].value = v[k]; }, v);
    await p.waitForTimeout(900);
    await p.screenshot({ path: OUT + `web_fire_${i++}.png`, clip: { x: 0, y: 380, width: 420, height: 520 } });
  }
  await b.close();
})();
