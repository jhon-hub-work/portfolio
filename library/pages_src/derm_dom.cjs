const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  await page.goto('https://dryoungedit.com', { waitUntil: 'networkidle', timeout: 45000 });
  await page.waitForTimeout(2500);
  const info = await page.evaluate(() => {
    const out = [];
    document.querySelectorAll('*').forEach(el => {
      const cs = getComputedStyle(el);
      const r = el.getBoundingClientRect();
      const tag = el.tagName.toLowerCase();
      if (['img','video','canvas','picture','svg','iframe'].includes(tag) || (cs.backgroundImage && cs.backgroundImage !== 'none')) {
        out.push([tag, el.className && el.className.toString().slice(0,40), cs.backgroundImage.slice(0,60), Math.round(r.x), Math.round(r.y + scrollY), Math.round(r.width), Math.round(r.height)].join(' | '));
      }
    });
    return out;
  });
  console.log(info.join('\n'));
  await browser.close();
})();
