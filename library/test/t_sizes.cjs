const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const OUT = 'D:/Work/Claude/portfolio/library/renders/';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  for (const [w, h, tag] of [[1280, 720, '1280x720'], [1920, 1080, '1920x1080'], [1024, 768, '1024x768'], [820, 1180, '820x1180']]) {
    const p = await (await b.newContext({ viewport: { width: w, height: h } })).newPage();
    await p.goto('http://localhost:8899/index.html?assets=library/test/standin_new/', { waitUntil: 'load' });
    await p.waitForTimeout(600);
    await p.click('#enter');
    await p.waitForFunction(() => document.body.dataset.ready || document.body.dataset.state === 'idle', null, { timeout: 90000 });
    await p.waitForTimeout(1800);
    await p.screenshot({ path: OUT + `web_size_${tag}.png` });
    console.log(tag, await p.evaluate(() => document.body.dataset.state + ' ' + (window.__lib ? '3d' : '2d')));
    await p.close();
  }
  await b.close();
})();
