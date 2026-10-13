const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const URL = 'http://localhost:8899/index.html?assets=library/test/standin/';
const KEY = process.argv[2] || 'green';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on('console', m => { if (['error', 'warning'].includes(m.type())) console.log('[console]', m.type(), m.text().slice(0, 240)); });
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 400)));
  await p.goto(URL, { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 60000 });
  await p.waitForTimeout(1000);
  const r = await p.evaluate(k => { const S = window.__lib.S; const out = []; for (let y = 300; y < 650; y += 30) for (let x = 400; x < 1300; x += 8) if (S.pickBook(x, y) === k) out.push({ x, y }); return out[Math.floor(out.length / 2)]; }, KEY);
  await p.mouse.click(r.x, r.y);
  await p.waitForFunction(() => document.body.dataset.state === 'reading', null, { timeout: 90000 });
  await p.waitForTimeout(1500);
  await p.keyboard.press('ArrowRight'); await p.waitForTimeout(2500);
  await p.screenshot({ path: OUT + `web_09_${KEY}_video.png` });
  // drag the right page edge to the left
  const box = await p.evaluate(() => ({ w: innerWidth, h: innerHeight }));
  await p.mouse.move(box.w * 0.78, box.h * 0.55); await p.mouse.down();
  for (let i = 1; i <= 10; i++) { await p.mouse.move(box.w * 0.78 - i * 55, box.h * 0.5); await p.waitForTimeout(40); }
  await p.screenshot({ path: OUT + `web_10_${KEY}_drag.png` });
  await p.mouse.up(); await p.waitForTimeout(2500);
  await p.screenshot({ path: OUT + `web_11_${KEY}_afterdrag.png` });
  console.log('spread', await p.evaluate(() => window.__lib.flow.state.ob.spread));
  await b.close();
})();
