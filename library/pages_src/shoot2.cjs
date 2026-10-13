// Scroll-slice captures (1440x900) of each live site, to pick the best sections. Output raw/<name>-s<N>.png
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const sites = { wave3: 'https://wave3collectiveph.com', salo: 'https://saloph.com', ytauto: 'https://ytautomationbyjhon.vercel.app', derm: 'https://dryoungedit.com' };
(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  for (const [name, url] of Object.entries(sites)) {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await ctx.newPage();
    try { await page.goto(url, { waitUntil: 'networkidle', timeout: 45000 }); } catch (e) {}
    await page.waitForTimeout(3500);
    const h = await page.evaluate(() => document.documentElement.scrollHeight);
    console.log(name, 'height', h);
    const n = Math.min(8, Math.ceil(h / 900));
    for (let i = 0; i < n; i++) {
      await page.evaluate(y => window.scrollTo(0, y), i * 900);
      await page.waitForTimeout(1200);
      await page.screenshot({ path: `D:/Work/Claude/portfolio/library/pages_src/raw/${name}-s${i}.png` });
    }
    await ctx.close();
  }
  await browser.close();
})();
