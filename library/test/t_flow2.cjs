const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const URL = process.argv[2] || 'http://localhost:8899/index.html?assets=library/test/standin/';
const KEY = process.argv[3] || 'blue';
const W = +process.argv[4] || 1440, H = +process.argv[5] || 900;
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
  const p = await (await b.newContext({ viewport: { width: W, height: H } })).newPage();
  p.on('console', m => { if (['error', 'warning'].includes(m.type())) console.log('[console]', m.type(), m.text().slice(0, 240)); });
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 400)));
  await p.goto(URL, { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 60000 });
  await p.waitForTimeout(1500);
  const r = await p.evaluate(k => { const S = window.__lib.S; const out = []; for (let y = 300; y < 650; y += 30) for (let x = 400; x < 1300; x += 8) if (S.pickBook(x, y) === k) out.push({ x, y }); return out[Math.floor(out.length / 2)]; }, KEY);
  console.log('click at', r);
  await p.mouse.move(r.x - 5, r.y); await p.mouse.move(r.x, r.y); await p.waitForTimeout(500);
  await p.screenshot({ path: OUT + `web_03_hover_${KEY}.png` });
  console.log('hover class', await p.evaluate(() => document.body.className));
  await p.mouse.click(r.x, r.y);
  const t0 = Date.now(); let last = '', i = 0;
  while (Date.now() - t0 < 60000) {
    const st = await p.evaluate(() => document.body.dataset.state);
    if (st !== last) { console.log(((Date.now() - t0) / 1000).toFixed(1) + 's state ->', st); last = st; }
    if (i % 6 === 0) await p.screenshot({ path: OUT + `web_04_${KEY}_${String(i).padStart(2, '0')}.png` });
    i++;
    if (st === 'reading') break;
    await p.waitForTimeout(500);
  }
  await p.waitForTimeout(1500);
  await p.screenshot({ path: OUT + `web_05_${KEY}_reading.png` });
  // turn a page with the arrow key, then drag
  await p.keyboard.press('ArrowRight'); await p.waitForTimeout(2200);
  await p.screenshot({ path: OUT + `web_06_${KEY}_page2.png` });
  await p.keyboard.press('ArrowRight'); await p.waitForTimeout(2200);
  await p.screenshot({ path: OUT + `web_06_${KEY}_page3.png` });
  // close
  await p.click('#close');
  const t1 = Date.now(); last = ''; i = 0;
  while (Date.now() - t1 < 60000) {
    const st = await p.evaluate(() => document.body.dataset.state);
    if (st !== last) { console.log(((Date.now() - t1) / 1000).toFixed(1) + 's state ->', st); last = st; }
    if (i % 4 === 0) await p.screenshot({ path: OUT + `web_07_${KEY}_close_${String(i).padStart(2, '0')}.png` });
    i++;
    if (st === 'idle') break;
    await p.waitForTimeout(600);
  }
  await p.screenshot({ path: OUT + `web_08_${KEY}_back.png` });
  await b.close();
})();
