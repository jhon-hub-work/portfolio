const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const URL = process.argv[2], KEY = process.argv[3] || 'blue', PFX = process.argv[4] || 'web_open';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on('console', m => { if (['error', 'warning'].includes(m.type()) && !/404/.test(m.text())) console.log('[console]', m.type(), m.text().slice(0, 240)); });
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 400)));
  await p.goto(URL, { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 60000 });
  await p.waitForTimeout(1000);
  const r = await p.evaluate(k => { const S = window.__lib.S; const out = []; for (let y = 300; y < 650; y += 30) for (let x = 400; x < 1300; x += 8) if (S.pickBook(x, y) === k) out.push({ x, y }); return out[Math.floor(out.length / 2)]; }, KEY);
  await p.mouse.click(r.x, r.y);
  await p.waitForFunction(() => document.body.dataset.state === 'presenting', null, { timeout: 90000 });
  let n = 0;
  while (n < 14) {
    await p.screenshot({ path: OUT + `${PFX}_${String(n).padStart(2, '0')}.png` });
    const st = await p.evaluate(() => document.body.dataset.state);
    if (st === 'reading') break;
    n++;
  }
  await p.waitForTimeout(1200);
  await p.screenshot({ path: OUT + `${PFX}_reading.png` });
  await b.close();
})();
