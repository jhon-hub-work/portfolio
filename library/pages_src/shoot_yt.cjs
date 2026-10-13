const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  await p.goto('https://ytautomationbyjhon.vercel.app', { waitUntil: 'networkidle', timeout: 45000 });
  await p.waitForTimeout(2000);
  const y = await p.evaluate(() => { const el = [...document.querySelectorAll('h2,h3')].find(e => /29 days/i.test(e.textContent)); if (!el) return null; return el.getBoundingClientRect().top + scrollY; });
  console.log('section y', y);
  for (let s = 0; s < (y || 5400); s += 500) { await p.evaluate(v => window.scrollTo(0, v), s); await p.waitForTimeout(200); }
  await p.evaluate(v => window.scrollTo(0, v), (y || 5400) - 120);
  await p.waitForTimeout(4500);
  await p.addStyleTag({ content: '[class*=sticky],[class*=float]{display:none!important}' });
  await p.screenshot({ path: 'D:/Work/Claude/portfolio/library/pages_src/shots/ytauto_results.png' });
  await b.close();
})();
