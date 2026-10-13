const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const dir = process.argv[2];
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on('console', m => { if (['error', 'warning'].includes(m.type())) console.log('[console]', m.type(), m.text().slice(0, 240)); });
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 400)));
  await p.goto('http://localhost:8899/index.html?assets=library/test/' + dir + '/', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready || document.body.dataset.state === 'idle', null, { timeout: 60000 });
  await p.waitForTimeout(2000);
  console.log(await p.evaluate(() => { const S = window.__lib.S; return JSON.stringify({ books: Object.keys(S.books), clips: S.gltf.animations.map(a => a.name + ':' + a.duration.toFixed(2)), info: S.info, hand: !!S.handRig }); }));
  await p.screenshot({ path: OUT + 'web_load_' + dir + '.png' });
  await b.close();
})();
