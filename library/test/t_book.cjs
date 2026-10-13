const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist', '--enable-webgl'] });
  const p = await (await b.newContext({ viewport: { width: 1280, height: 800 } })).newPage();
  p.on('console', m => console.log('[console]', m.type(), m.text().slice(0, 200)));
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 300)));
  await p.goto('http://localhost:8899/library/test/book_test.html?open=1', { waitUntil: 'load' });
  await p.waitForFunction(() => window.__ready, null, { timeout: 30000 });
  await p.waitForTimeout(3500);
  await p.screenshot({ path: OUT + 'web_t1_open.png' });
  await p.evaluate(() => book.next(1.2));
  for (let i = 0; i < 4; i++) { await p.waitForTimeout(260); await p.screenshot({ path: OUT + `web_t2_turn${i}.png` }); }
  await p.waitForTimeout(1200);
  await p.screenshot({ path: OUT + 'web_t3_s1.png' });
  await b.close();
})();
