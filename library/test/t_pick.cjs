const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  await p.goto('http://localhost:8899/index.html?assets=library/test/standin/', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 60000 });
  await p.waitForTimeout(800);
  const out = await p.evaluate(() => {
    const S = window.__lib.S; const r = {};
    for (const k of ['red', 'blue', 'green']) r[k] = S.bookRect(k);
    const row = []; for (let x = 640; x < 1440; x += 40) row.push(x + ':' + S.pickBook(x, 461));
    return { r, row, names: Object.fromEntries(Object.entries(S.books).map(([k, v]) => [k, v.name + '/' + v.meshes.map(m => m.name).join(',')])) };
  });
  console.log(JSON.stringify(out, null, 1));
  await b.close();
})();
