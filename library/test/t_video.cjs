// Records the full blue flow (enter, grab, open, turn pages, close, put back) to library/renders/web_flow_<key>.webm
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const fs = require('fs');
const URL = process.argv[2] || 'http://localhost:8899/index.html';
const KEY = process.argv[3] || 'blue';
const OUTDIR = 'D:/Work/Claude/portfolio/library/renders/';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 }, recordVideo: { dir: OUTDIR + '_vid', size: { width: 1440, height: 900 } } });
  const p = await ctx.newPage();
  await p.goto(URL, { waitUntil: 'load' }); await p.waitForTimeout(1500);
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.waitForTimeout(2000);
  const r = await p.evaluate(k => { const S = window.__lib.S; const out = []; for (let y = 300; y < 650; y += 30) for (let x = 560; x < 1300; x += 8) if (S.pickBook(x, y) === k) out.push({ x, y }); return out[Math.floor(out.length / 2)]; }, KEY);
  await p.mouse.move(r.x - 30, r.y - 20); await p.mouse.move(r.x, r.y, { steps: 8 }); await p.waitForTimeout(900);
  await p.mouse.click(r.x, r.y);
  await p.waitForFunction(() => document.body.dataset.state === 'reading', null, { timeout: 120000 });
  await p.waitForTimeout(1500);
  for (let i = 0; i < 2; i++) { await p.keyboard.press('ArrowRight'); await p.waitForTimeout(2000); }
  await p.waitForTimeout(800);
  await p.click('#close');
  await p.waitForFunction(() => document.body.dataset.state === 'idle', null, { timeout: 120000 });
  await p.waitForTimeout(2000);
  const vid = p.video(); await ctx.close();
  const path = await vid.path(); fs.copyFileSync(path, OUTDIR + `web_flow_${KEY}.webm`); console.log('saved', OUTDIR + `web_flow_${KEY}.webm`);
  await b.close();
})();
