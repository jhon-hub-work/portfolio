const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const { spawn } = require('child_process');
(async () => {
  const srv = spawn('python', ['-m', 'http.server', '8977', '--bind', '127.0.0.1'], { cwd: 'D:/Work/Claude/portfolio', stdio: 'ignore' });
  await new Promise(r => setTimeout(r, 1500));
  const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist','--enable-webgl','--use-angle=d3d11'] });
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
  page.on('response', r => { if (r.status() >= 400) console.log('HTTP', r.status(), r.url()); });
  page.on('console', m => console.log('CONSOLE', m.type(), m.text()));
  await page.goto('http://127.0.0.1:8977/library/blender/export/loadtest/index.html?glb=/assets/library/scene.glb');
  await page.waitForFunction('window.__ready === true', null, { timeout: 120000 });
  await page.evaluate(() => window.shot(null, 1, 20)); console.log(await page.evaluate(() => JSON.stringify({ card: window.__card, fp: window.__fp, ft: window.__ft }))); 
  await browser.close(); srv.kill();
})();
