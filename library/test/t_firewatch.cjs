// Samples the hearth region every ~0.35 s during the whole flow; prints state + fire-pixel count (bright orange) per sample.
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const fs = require('fs');
const KEY = process.argv[2] || 'blue';
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist'] });
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  await p.goto('http://localhost:8899/index.html', { waitUntil: 'load' });
  await p.click('#enter');
  await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.waitForTimeout(1200);
  const r = await p.evaluate(k => { const S = window.__lib.S; const out = []; for (let y = 300; y < 650; y += 30) for (let x = 560; x < 1300; x += 8) if (S.pickBook(x, y) === k) out.push({ x, y }); return out[Math.floor(out.length / 2)]; }, KEY);
  const samples = [];
  const grab = async () => { const st = await p.evaluate(() => document.body.dataset.state); const buf = await p.screenshot({ clip: { x: 0, y: 560, width: 200, height: 300 } }); samples.push({ st, t: Date.now(), buf }); };
  await grab();
  await p.mouse.click(r.x, r.y);
  const t0 = Date.now();
  while (Date.now() - t0 < 60000) { await grab(); const st = samples[samples.length - 1].st; if (st === 'reading') break; }
  await p.keyboard.press('Escape');
  await p.waitForFunction(() => document.body.dataset.state === 'closing' || document.body.dataset.state === 'idle', null, { timeout: 20000 }).catch(() => {});
  const t1 = Date.now();
  while (Date.now() - t1 < 60000) { await grab(); if (samples[samples.length - 1].st === 'idle') break; }
  await b.close();
  fs.mkdirSync('D:/Temp/claude/D--Work-Claude/bcecf7ea-d079-4eb3-b4f8-501e66b96b48/scratchpad/fw', { recursive: true });
  samples.forEach((s, i) => fs.writeFileSync(`D:/Temp/claude/D--Work-Claude/bcecf7ea-d079-4eb3-b4f8-501e66b96b48/scratchpad/fw/${i}_${s.st}.png`, s.buf));
  console.log('samples', samples.length);
})();
