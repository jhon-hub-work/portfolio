const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: 'reduce' })).newPage();
  p.on('console', m => { if (['error', 'warning'].includes(m.type()) && !/404/.test(m.text())) console.log('[console]', m.type(), m.text().slice(0, 240)); });
  p.on('pageerror', e => console.log('[pageerror]', e.message.slice(0, 400)));
  await p.goto('http://localhost:8899/index.html?assets=library/test/standin/', { waitUntil: 'load' });
  await p.waitForTimeout(800);
  await p.click('#enter'); await p.waitForTimeout(1500);
  await p.screenshot({ path: OUT + 'web_2d_desk_01.png' });
  await p.click('.hot[data-key="blue"]'); await p.waitForTimeout(1200);
  await p.keyboard.press('ArrowRight'); await p.waitForTimeout(700);
  await p.screenshot({ path: OUT + 'web_2d_desk_02.png' });
  console.log(await p.evaluate(() => document.querySelector('.b2-count').textContent));
  await b.close();
})();
