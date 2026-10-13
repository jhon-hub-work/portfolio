const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
const URL = process.argv[2] || 'http://localhost:8899/index.html?assets=library/test/standin/';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true });
  const ctx = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const p = await ctx.newPage();
  p.on('console', m => { if (['error', 'warning'].includes(m.type())) console.log('[console]', m.type(), m.text().slice(0, 240)); });
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 400)));
  const reqs = []; p.on('response', async r => { try { const l = r.headers()['content-length']; reqs.push([r.url().split('/').slice(-2).join('/'), +l || 0]); } catch (e) {} });
  await p.goto(URL, { waitUntil: 'load' });
  await p.waitForTimeout(1200);
  await p.screenshot({ path: OUT + 'web_phone_01_poster.png' });
  await p.tap('#enter');
  await p.waitForTimeout(1200);
  await p.screenshot({ path: OUT + 'web_phone_02_enter.png' });
  console.log('state', await p.evaluate(() => document.body.dataset.state), 'hots', await p.evaluate(() => document.querySelectorAll('.hot').length));
  await p.waitForTimeout(2600);
  await p.tap('.hot[data-key="blue"]');
  await p.waitForTimeout(1500);
  await p.screenshot({ path: OUT + 'web_phone_03_book.png' });
  await p.tap('.b2-nav button:last-child'); await p.waitForTimeout(900);
  await p.screenshot({ path: OUT + 'web_phone_04_next.png' });
  // swipe
  const box = await p.locator('.b2-deck').boundingBox();
  await p.touchscreen.tap(box.x + 5, box.y + 5).catch(() => {});
  for (let i = 0; i < 2; i++) {
    await p.evaluate(async () => {
      const deck = document.querySelector('.b2-deck'); const r = deck.getBoundingClientRect();
      const fire = (type, x, y) => deck.dispatchEvent(new PointerEvent(type, { bubbles: true, clientX: x, clientY: y, pointerId: 5, pointerType: 'touch' }));
      fire('pointerdown', r.right - 30, r.top + r.height / 2);
      for (let k = 1; k <= 8; k++) { window.dispatchEvent(new PointerEvent('pointermove', { clientX: r.right - 30 - k * 30, clientY: r.top + r.height / 2, pointerId: 5 })); await new Promise(r => setTimeout(r, 16)); }
      window.dispatchEvent(new PointerEvent('pointerup', { clientX: r.right - 270, clientY: r.top + r.height / 2, pointerId: 5 }));
    });
    await p.waitForTimeout(800);
  }
  await p.screenshot({ path: OUT + 'web_phone_05_swiped.png' });
  console.log('count', await p.textContent('.b2-count'));
  await p.tap('.b2-close'); await p.waitForTimeout(800);
  await p.tap('.hot[data-key="green"]'); await p.waitForTimeout(1500);
  await p.tap('.b2-nav button:last-child'); await p.waitForTimeout(600); await p.tap('.b2-nav button:last-child'); await p.waitForTimeout(1500);
  await p.screenshot({ path: OUT + 'web_phone_06_green_video.png' });
  await p.tap('.b2-close'); await p.waitForTimeout(800);
  await p.tap('.hot[data-key="red"]'); await p.waitForTimeout(1500);
  await p.screenshot({ path: OUT + 'web_phone_07_red.png' });
  let tot = 0; for (const [u, l] of reqs) tot += l;
  console.log('requests', reqs.length, 'bytes (content-length)', tot);
  await b.close();
})();
