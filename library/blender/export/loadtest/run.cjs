// Load test: serves D:\Work\Claude\portfolio on :8977, opens loadtest/index.html in headless Edge (never Chrome), plays every clip and screenshots.
//   node run.cjs [--glb /assets/library/scene.glb] [--env emissive|lit] [--prefix web_export] [--frames green:1,94,132,180,204;blue:...]
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf('--' + k); return i >= 0 ? args[i + 1] : d; };
const glb = opt('glb', '/assets/library/scene.glb');
const env = opt('env', 'emissive');
const prefix = opt('prefix', 'web_export');
const extra = opt('q', '');
const PORT = 8977;
const OUT = 'D:/Work/Claude/portfolio/library/renders';
const plan = opt('frames', 'rest:1;green:1,94,132,160,204;blue:1,94,132,177,228;red:1,94,132,160,204');

(async () => {
  const srv = spawn('python', ['-m', 'http.server', String(PORT), '--bind', '127.0.0.1'], { cwd: 'D:/Work/Claude/portfolio', stdio: 'ignore' });
  await new Promise(r => setTimeout(r, 1500));
  const browser = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist', '--enable-webgl', '--use-angle=d3d11'] });
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
  const errs = [];
  page.on('console', m => { if (['error', 'warning'].includes(m.type())) errs.push(m.type() + ': ' + m.text()); });
  page.on('pageerror', e => errs.push('pageerror: ' + e.message));
  const reqs = []; page.on('response', r => { reqs.push([r.url(), r.headers()['content-length']]); if (r.status() >= 400) errs.push('HTTP ' + r.status() + ' ' + r.url()); });
  await page.goto(`http://127.0.0.1:${PORT}/library/blender/export/loadtest/index.html?glb=${encodeURIComponent(glb)}&env=${env}&${extra}`);
  await page.waitForFunction('window.__ready === true', null, { timeout: 120000 }).catch(e => errs.push('timeout waiting for ready: ' + e.message));
  const info = await page.evaluate('window.__info');
  console.log('INFO', JSON.stringify(info));
  for (const part of plan.split(';')) {
    const [clip, fr] = part.split(':');
    for (const f of fr.split(',').map(Number)) {
      await page.evaluate(([c, f]) => window.shot(c === 'rest' ? null : 'grab_' + c, f, 20), [clip, f]);
      const file = path.join(OUT, `${prefix}_${clip}_${String(f).padStart(3, '0')}.png`);
      await page.screenshot({ path: file });
      console.log('SHOT', file);
    }
  }
  console.log('ERRORS', JSON.stringify(errs.slice(0, 20)));
  await browser.close();
  srv.kill();
})().catch(e => { console.error('FAIL', e); process.exit(1); });
