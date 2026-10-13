// Captures live-site screenshots with Edge (never Chrome). Output: library/pages_src/raw/<name>-<desk|phone>.png
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const sites = {
  wave3: 'https://wave3collectiveph.com',
  salo: 'https://saloph.com',
  ytauto: 'https://ytautomationbyjhon.vercel.app',
  derm: 'https://dryoungedit.com',
};
(async () => {
  const browser = await chromium.launch({ channel: 'msedge', headless: true });
  for (const [name, url] of Object.entries(sites)) {
    for (const [kind, vp, mobile] of [['desk', { width: 1440, height: 900 }, false], ['phone', { width: 390, height: 844 }, true]]) {
      const ctx = await browser.newContext({ viewport: vp, deviceScaleFactor: kind === 'desk' ? 1 : 2, isMobile: mobile, hasTouch: mobile });
      const page = await ctx.newPage();
      try {
        await page.goto(url, { waitUntil: 'networkidle', timeout: 45000 });
      } catch (e) { console.log(name, kind, 'goto warn', e.message.slice(0, 80)); }
      await page.waitForTimeout(2500);
      // dismiss typical cookie/consent overlays? leave as is; look at the result
      await page.screenshot({ path: `D:/Work/Claude/portfolio/library/pages_src/raw/${name}-${kind}.png` });
      console.log('shot', name, kind, await page.title());
      await ctx.close();
    }
  }
  await browser.close();
})();
