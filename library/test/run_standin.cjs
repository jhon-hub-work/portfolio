const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const fs = require('fs');
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true });
  const p = await (await b.newContext()).newPage();
  p.on('pageerror', e => console.log('[pageerror]', e.message));
  p.on('console', m => m.type() === 'error' && console.log('[console]', m.text()));
  await p.goto('http://localhost:8899/library/test/make_standin.html');
  await p.waitForFunction(() => window.__done || window.__err, null, { timeout: 60000 });
  const err = await p.evaluate(() => window.__err); if (err) throw new Error(err);
  const b64 = await p.evaluate(() => window.__glb);
  fs.mkdirSync('D:/Work/Claude/portfolio/library/test/standin', { recursive: true });
  fs.writeFileSync('D:/Work/Claude/portfolio/library/test/standin/scene.glb', Buffer.from(b64, 'base64'));
  console.log('glb bytes', Buffer.from(b64, 'base64').length);
  fs.writeFileSync('D:/Work/Claude/portfolio/library/test/standin/clips.json', JSON.stringify({
    fps: 24,
    grab_red: { end: 204, grip: 132, ready: 204 },
    grab_blue: { end: 228, grip: 132, ready: 228, landing: 170 },
    grab_green: { end: 204, grip: 132, ready: 204 },
  }));
  await b.close();
})();
