// Measures bytes over the wire (response body + headers) per phase: first paint, 3D ready after Enter, then each book.
//   node t_weight.cjs [url] [desk|phone]
const { chromium } = require('D:/Work/Claude/career-ops/node_modules/playwright-core');
const URL = process.argv[2] || 'http://localhost:8899/index.html';
const KIND = process.argv[3] || 'desk';
const gz = require('zlib');
const fs = require('fs');
(async () => {
  const b = await chromium.launch({ channel: 'msedge', headless: true, args: ['--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'] });
  const ctx = await b.newContext(KIND === 'phone' ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true } : { viewport: { width: 1440, height: 900 } });
  const p = await ctx.newPage();
  let phase = 'first-paint'; const rows = [];
  p.on('requestfinished', async req => {
    try {
      const s = await req.sizes(); const u = req.url();
      let bytes = s.responseBodySize + s.responseHeadersSize;
      let note = '';
      // local files are served uncompressed by python http.server: report what gzip would send for text assets
      if (/localhost/.test(u) && /\.(js|css|html|json|svg)(\?|$)/.test(u)) { const path = 'D:/Work/Claude/portfolio' + decodeURIComponent(new globalThis.URL(u).pathname); try { const g = gz.gzipSync(fs.readFileSync(path)).length; note = `raw ${s.responseBodySize} -> gzip ${g}`; bytes = g + 300; } catch (e) {} }
      rows.push({ phase, u: u.replace(/^https?:\/\/[^/]+/, '').slice(0, 90), host: new globalThis.URL(u).host, bytes, note });
    } catch (e) {}
  });
  await p.goto(URL, { waitUntil: 'load' });
  await p.waitForTimeout(2500);
  const dump = () => { const by = {}; rows.forEach(r => { by[r.phase] = (by[r.phase] || 0) + r.bytes; }); return by; };
  console.log('after first paint', JSON.stringify(dump()));
  phase = 'enter';
  await p.click('#enter');
  if (KIND === 'desk') await p.waitForFunction(() => document.body.dataset.ready, null, { timeout: 90000 });
  await p.waitForTimeout(4000);
  console.log('after enter', JSON.stringify(dump()));
  const keys = ['blue', 'green', 'red'];
  for (const k of keys) {
    phase = 'book-' + k;
    if (KIND === 'desk') {
      const r = await p.evaluate(kk => { const S = window.__lib.S; const out = []; for (let y = 300; y < 650; y += 30) for (let x = 400; x < 1300; x += 8) if (S.pickBook(x, y) === kk) out.push({ x, y }); return out[Math.floor(out.length / 2)]; }, k);
      await p.mouse.click(r.x, r.y);
      await p.waitForFunction(() => document.body.dataset.state === 'reading', null, { timeout: 120000 });
      await p.waitForTimeout(2500);
      // turn through all spreads of this book
      for (let i = 0; i < 12; i++) { await p.keyboard.press('ArrowRight'); await p.waitForTimeout(1300); }
      await p.click('#close');
      await p.waitForFunction(() => document.body.dataset.state === 'idle', null, { timeout: 120000 });
    } else {
      await p.tap(`.hot[data-key="${k}"]`); await p.waitForTimeout(1500);
      for (let i = 0; i < 14; i++) { await p.keyboard.press('ArrowRight'); await p.waitForTimeout(250); }
      await p.tap('.b2-close'); await p.waitForTimeout(900);
    }
    console.log('after', k, JSON.stringify(dump()));
  }
  const tot = {}; rows.forEach(r => { tot[r.phase] = (tot[r.phase] || 0) + r.bytes; });
  const kb = n => (n / 1024).toFixed(0) + ' KB';
  console.log('\nPER PHASE'); Object.entries(tot).forEach(([k, v]) => console.log(' ', k.padEnd(14), kb(v)));
  console.log('\nBIGGEST'); rows.sort((a, c) => c.bytes - a.bytes).slice(0, 16).forEach(r => console.log(' ', kb(r.bytes).padStart(8), r.phase.padEnd(12), r.host.slice(0, 18).padEnd(18), r.u, r.note));
  fs.writeFileSync('D:/Work/Claude/portfolio/library/renders/web_weight_' + KIND + '.json', JSON.stringify({ per_phase: tot, rows }, null, 1));
  await b.close();
})();
