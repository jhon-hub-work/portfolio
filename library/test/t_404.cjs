const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  p.on('response', r => { if (r.status() >= 400) console.log(r.status(), r.url()); });
  await p.goto(process.argv[2] || 'http://localhost:8899/index.html?assets=library/test/standin/', { waitUntil: 'networkidle' });
  await b.close();
})();
