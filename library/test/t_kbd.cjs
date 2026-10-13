const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on('console', m => { if (['error'].includes(m.type()) && !/404/.test(m.text())) console.log('[console]', m.text().slice(0, 200)); });
  await p.goto('http://localhost:8899/index.html?assets=library/test/standin_new/', { waitUntil: 'load' });
  // keyboard only: Tab to Enter, press Enter
  for (let i = 0; i < 8; i++) { await p.keyboard.press('Tab'); const id = await p.evaluate(() => document.activeElement.id || document.activeElement.className || document.activeElement.tagName); if (id === 'enter') break; }
  console.log('focused', await p.evaluate(() => document.activeElement.id));
  await p.keyboard.press('Enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.waitForTimeout(800);
  const seen = [];
  for (let i = 0; i < 12; i++) { await p.keyboard.press('Tab'); const d = await p.evaluate(() => { const a = document.activeElement; return a.dataset && a.dataset.key ? 'hot:' + a.dataset.key : (a.id || a.tagName); }); seen.push(d); if (d === 'hot:blue') break; }
  console.log('tab order', seen.join(' > '));
  await p.screenshot({ path: OUT + 'web_kbd_focus.png' });
  await p.keyboard.press('Enter');
  await p.waitForFunction(() => document.body.dataset.state === 'reading', null, { timeout: 90000 });
  console.log('reading after Enter on blue; focus', await p.evaluate(() => document.activeElement.id));
  await p.keyboard.press('ArrowRight'); await p.waitForTimeout(1500);
  console.log('spread', await p.evaluate(() => window.__lib.flow.state.ob.spread), 'links', await p.evaluate(() => document.querySelectorAll('#bookLinks a').length));
  await p.keyboard.press('Escape');
  await p.waitForFunction(() => document.body.dataset.state === 'idle', null, { timeout: 90000 });
  console.log('back to idle after Escape; focus', await p.evaluate(() => document.activeElement.tagName + '.' + document.activeElement.className));
  await b.close();
})();
