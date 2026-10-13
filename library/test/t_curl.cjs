const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1000, height: 640 } })).newPage();
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 300)));
  await p.goto('http://localhost:8899/library/test/book_test.html?open=1&cy=0.12&cz=0.6', { waitUntil: 'load' });
  await p.waitForFunction(() => window.__ready, null, { timeout: 30000 });
  await p.waitForTimeout(3500);
  await p.evaluate(() => { book.setSpread(2); });
  await p.waitForTimeout(800);
  await p.evaluate(() => { book.dragStart(1); });
  let i = 0;
  for (const v of [0.12, 0.3, 0.5, 0.7, 0.88]) {
    await p.evaluate(v => book.dragTo(v), v); await p.waitForTimeout(300);
    await p.screenshot({ path: OUT + `web_curl_${i++}.png` });
  }
  await b.close();
})();
