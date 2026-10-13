const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1600, height: 900 } })).newPage();
  await p.goto('http://localhost:8899/index.html?assets=library/test/standin_new/', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.addStyleTag({ content: '.bar,.intro,.hots,#grain,#shade{display:none!important}' });
  await p.evaluate(() => { const S = window.__lib.S; S.par.tx = S.par.ty = S.par.x = S.par.y = 0; for (const b of Object.values(S.books)) if (b.pages) b.pages.visible = false; });
  await p.waitForTimeout(1500);
  await p.screenshot({ path: OUT + 'web_nopages.png', clip: { x: 500, y: 100, width: 800, height: 700 } });
  console.log(await p.evaluate(() => JSON.stringify(Object.values(window.__lib.S.books).map(b => ({ k: b.key, pages: b.pages && b.pages.name, shell: b.shell && b.shell.name, mats: b.shell && (Array.isArray(b.shell.material) ? b.shell.material.map(m => m.name) : b.shell.material.name) })))));
  await b.close();
})();
